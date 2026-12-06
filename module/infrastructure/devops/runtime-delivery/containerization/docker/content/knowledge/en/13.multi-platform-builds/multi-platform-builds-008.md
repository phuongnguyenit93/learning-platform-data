# Binary Dependencies, System Libraries, and exec format error

A Docker image can build cleanly on an `amd64` laptop, push to a registry, and pull onto an `arm64` server, yet fail on startup with `exec format error`. Another scenario: the binary exists, execute permission is granted, the CPU architecture even matches, yet the runtime reports `no such file or directory`. Sometimes a Node.js app runs fine on Debian yet its native module fails to load after switching to Alpine.

These errors typically relate to the **target platform (OS/architecture/variant)**, **executable format**, **dynamic loader**, **shared libraries**, or **how artifacts are copied between stages**. Running `docker build` cleanly does not guarantee the final artifact runs on every machine; you must determine which platform the binary was compiled for and whether the runtime image holds the exact components the binary requires.

This lesson belongs to the **Multi-Platform Builds** chapter of Docker, combining Docker Engine, images/manifests, Dockerfiles, BuildKit/Buildx, multi-stage builds, networking, volumes, resource limits, and supply chain security. The focus is on understanding root causes and diagnosing errors rather than blindly retrying `--platform`.

After this lesson, you will be able to:

- Distinguish `linux/amd64`, `linux/arm64`, `linux/arm/v7`, and the roles of OS/architecture/variant.
- Explain the differences among `exec format error`, missing ELF interpreter, missing shared library, wrong libc, and permission errors.
- Read image metadata, multi-platform manifests, and binary architecture details.
- Use Buildx, `BUILDPLATFORM`/`TARGETPLATFORM`/`TARGETOS`/`TARGETARCH`, and Go cross-compilation.
- Understand QEMU emulation limits, native builders, and when native dependencies must be built for the right platform.
- Design runtime stages containing the proper binary, shared libraries, CA certificates, writable directories, and execute permissions.
- Test per platform instead of drawing conclusions solely from a successful build/push.

## 1. Three Compatibility Layers Must Align

An application executing inside a container relies on at least three layers:

1. **Image platform:** OS and architecture declared by the manifest/image config, e.g., `linux/amd64`.
2. **Binary platform:** operating system, CPU ISA, and ABI the program was actually compiled for, e.g., ELF x86-64 Linux or ELF AArch64 Linux.
3. **Runtime dependencies:** dynamic loader, libc, `.so` files, CA certificates, timezone/locale data, interpreters, and other files the app needs.

Docker does not always verify all three layers completely at build time. A Dockerfile can copy an ARM binary into an image whose metadata claims `linux/amd64`. The manifest points to a valid image, yet the kernel cannot run the binary on an x86-64 host without a compatible emulation layer.

~~~mermaid
flowchart TD
    A["docker run / Compose"] --> B["Select image by OS/arch/variant"]
    B --> C["Runtime starts ENTRYPOINT/CMD"]
    C --> D{"Executable matches CPU/OS/format?"}
    D -->|No| E["exec format error or other loader error"]
    D -->|Yes| F{"Interpreter and shared libs exist?"}
    F -->|No| G["No such file, shared-library load error"]
    F -->|Yes| H{"Permissions and runtime config valid?"}
    H -->|No| I["Permission denied / config error"]
    H -->|Yes| J["Application starts running"]
~~~

A smaller image is not always better if dependencies are missing. A multi-stage Dockerfile should copy **sufficient** artifacts and runtime data rather than assuming copying a single binary file always works.

## 2. What Is OS/Architecture/Variant?

In Docker, a platform is typically written as:

~~~text
os/architecture[/variant]
~~~

Examples:

| Platform | Common Meaning | Notes |
| --- | --- | --- |
| `linux/amd64` | Linux, x86-64 architecture | Common on Intel/AMD servers |
| `linux/arm64` | Linux, 64-bit AArch64 | ARM servers, some ARM developer machines |
| `linux/arm/v7` | Linux, 32-bit ARM variant v7 | **Not** equivalent to arm64 |
| `linux/386` | Linux, 32-bit x86 | Must have compatible image and program |
| `windows/amd64` | Windows containers on x86-64 | Cannot run by default as a Linux container |

The name `amd64` is an architecture name per Docker/Go convention; the physical CPU can be made by Intel or AMD. `arm64` is 64-bit, completely distinct from 32-bit `arm/v7`. Platform is not merely CPU type: `windows/amd64` and `linux/amd64` are both x86-64 yet differ in operating system, executable format, and runtime API.

**Host platform, build platform, and target platform can differ.** For instance, on an ARM64 laptop running Docker Desktop, the builder can build locally for `linux/arm64`, or use a cross-compiler to produce a `linux/amd64` binary. With QEMU emulation, parts of an `amd64` build can even run on an ARM64 host despite not being native.

### 2.1. Docker Engine, Docker Desktop, and host

Docker Desktop on Windows/macOS runs Linux containers through a Linux/VM backend. Thus `uname -m` inside a container or PIDs from `docker inspect` reflect the executing Linux/backend environment, not necessarily the Windows host's CPU string or processes as a user might expect.

Reference commands:

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

`docker info` reports the Docker Engine's OS/architecture. `docker buildx ls` lists builders, drivers, and recorded platforms; `docker buildx inspect --bootstrap` initializes/inspects the active builder. An advertised platform list **is not proof** every application on that platform will run cleanly, especially when emulators or custom native libraries are needed.

## 3. How Does a Manifest List / OCI Image Index Pick the Right Variant?

A multi-platform image tag can point to an **OCI image index** or Docker manifest list. The index contains multiple descriptors pointing to per-platform image manifests. On pull/run, client and Engine typically select the variant matching the requested platform and runtime capabilities.

~~~mermaid
flowchart TD
    A["registry.example/app:1"] --> B["OCI index / manifest list"]
    B --> C["linux/amd64 manifest"]
    B --> D["linux/arm64 manifest"]
    B --> E["linux/arm/v7 manifest"]
    C --> F["x86-64 Config + layers"]
    D --> G["AArch64 Config + layers"]
    E --> H["ARMv7 Config + layers"]
~~~

A tag **does not have to** be multi-platform. It can point solely to a single-platform image. Having multiple platforms listed in an index also does not prove the actual binaries inside each image match the architecture, because a Dockerfile might copy the wrong artifact.

Commands to know:

~~~bash
docker buildx imagetools inspect alpine:3.21
docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:3.21
~~~

The first command inspects multi-platform manifests/metadata from the referenced image (typically a registry); the second inspects **the image variant in the local image store**, depending on what you pulled and the backend/image store. They do not return the exact same list.

If `alpine:3.21` is not yet in the local store, pull the image first; `docker buildx imagetools inspect` requires access to the registry source. Do not conclude an image supports only one architecture merely because `docker image inspect` displays one `Architecture` value.

### 3.1. What does `--platform` do and not do?

~~~bash
docker pull --platform linux/amd64 alpine:3.21
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
~~~

`--platform` requests selecting the image/variant for a platform. It **does not turn** an ARM CPU into an x86-64 CPU, nor recompile a mispackaged application. If the host does not run that platform natively, configured emulation like QEMU is needed, or a matching host must be used. On some setups, pull succeeds yet `docker run` still fails when execution begins.

Do not use `--platform` to mask packaging bugs. If an image is tagged `linux/arm64` yet contains an x86-64 binary, fix **the image build** rather than just swapping runtime flags.

## 4. `exec format error`: Where Does the Error Occur?

A common message:

~~~text
exec /app/server: exec format error
~~~

On Linux, this kind of error typically appears when the kernel/runtime does not recognize a runnable executable: for example, an ELF binary compiled for another CPU, an executable in the wrong format for the current environment, or a script missing a proper shebang when executed directly. It can also appear when running a program via unconfigured emulation.

Cause categories:

| Cause | Example | How to Verify |
| --- | --- | --- |
| Wrong CPU architecture | AArch64 ELF on Linux x86-64 without emulator | `file`, `readelf -h` on binary vs. runtime platform |
| Wrong OS/binary format | macOS Mach-O or Windows PE file in a Linux container | Inspect file format and build method |
| Image metadata mismatches artifact | Image declares `arm64` yet `COPY`ed an `amd64` binary by mistake | Check both image config **and** ELF header |
| Script without shebang | `ENTRYPOINT ["/app/start.sh"]` yet file does not begin with `#!` | Inspect first line of script and execute bit |
| Emulation not ready | Running ARM64 on x86-64 without binfmt/QEMU support | Test on native ARM64; inspect builder and binfmt |
| Corrupted or wrongly downloaded script/binary | HTML/error response saved under executable filename | Check file type and source checksum |

**Not every startup error is an `exec format error`.** If the binary has the right architecture yet the dynamic loader listed in ELF does not exist, Linux typically returns an error like `no such file or directory`. If the loader exists yet a required library is missing, the message may be `error while loading shared libraries`. If the file lacks execute permission, the message is `permission denied`. Read the **exact error text** and follow an ordered inspection rather than trying to fix everything with `chmod +x`.

### 4.1. Distinguishing common error messages

| Symptom | Primary Hypothesis | Check |
| --- | --- | --- |
| `exec format error` | Wrong architecture/OS/format; script missing shebang | ELF header, script first line, platform |
| `no such file or directory` even when file exists | Missing interpreter/ELF loader; bad path; CRLF in shebang | `readelf -l`, `file`, line endings |
| `error while loading shared libraries: libX.so...` | Missing shared library or search path | `ldd`/`readelf -d` in compatible environment |
| `Permission denied` | Missing execute bit, directory permissions, `noexec` mount, or policy | `ls -l`, `id`, mount/LSM |
| `exec user process caused: ...` | Runtime error chain; root cause follows the colon | Read the specific trailing error |
| `Illegal instruction` | Binary uses CPU instructions absent on target CPU | Compiler flags, ISA baseline, real platform |
| `Cannot find module` or `invalid ELF header` in Node | Native addon has wrong ABI/platform or file is corrupted | `node_modules`, Node ABI, libc, arch |
| `GLIBC_2.xx not found` | Runtime glibc version is too old for the binary | Required vs. available glibc version |

These are diagnostic hints, not a strict 1-to-1 error mapping. For example, a CRLF script may report `bad interpreter` or `not found` depending on the shell and invocation; permissions and security policies can also interact.

## 5. ELF Header and Dynamic Loader: Two Different Checks

Linux binaries typically use **ELF (Executable and Linkable Format)**. The ELF header describes executable type, architecture (`e_machine`), 32/64-bit, and related fields. A **dynamically linked** binary also specifies the path to a loader program (ELF interpreter) such as:

~~~text
/lib64/ld-linux-x86-64.so.2
/lib/ld-musl-x86-64.so.1
/lib/ld-linux-aarch64.so.1
~~~

These are **examples** of loader paths for certain runtimes, not an exhaustive mandatory list across all distributions. The kernel must locate the corresponding interpreter; the interpreter must then find every shared library the program needs.

In a **Linux debug environment with appropriate tools**, you can inspect:

~~~bash
file /path/to/server
readelf -h /path/to/server
readelf -l /path/to/server
readelf -d /path/to/server
~~~

These tools are absent in `scratch` and many minimal images. If checking from a build stage, install them in a **controlled debug stage**; there is no need to add them to production images. `readelf -l` shows which interpreter the program requests; `readelf -d` shows `NEEDED` libraries for dynamic ELFs. `file` usually indicates `x86-64` or `aarch64`.

Condensed example output of an x86-64 ELF:

~~~text
ELF 64-bit LSB executable, x86-64 ...
Machine: Advanced Micro Devices X86-64
Requesting program interpreter: /lib64/ld-linux-x86-64.so.2
~~~

If the runtime image is Alpine (musl) while the binary was compiled against glibc and expects `/lib64/ld-linux-x86-64.so.2`, merely `COPY`ing the binary into Alpine does not make the glibc loader appear. The result can be a "no such file or directory" error even though the binary is right there.

### 5.1. `glibc` and `musl` are not arbitrarily interchangeable

Debian/Ubuntu typically use **glibc**, whereas Alpine primarily uses **musl libc**. System libraries cannot simply be copied piecemeal from one distribution to another.

Example:

~~~dockerfile
# ABI-RISK PATTERN: building on Debian then blindly copying to Alpine.
FROM debian:bookworm AS build
# Compile a binary depending on glibc...

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /usr/local/bin/server
CMD ["/usr/local/bin/server"]
~~~

This snippet illustrates **risk**, not a complete buildable Dockerfile since no command builds `/out/server`. Choose the runtime base according to the actual artifact's ABI and shared libraries. For a glibc binary, using Debian slim or a compatible glibc runtime image is usually much simpler than trying to patch Alpine for compatibility.

### 5.2. Static and dynamic linking

| Type | Pros | What to Verify |
| --- | --- | --- |
| Static / few dynamic dependencies | Easy to place in `scratch`/distroless, minimal runtime files | CPU/OS, CA certificates, timezone, DNS policy, filesystem |
| Dynamic | Can leverage security-patched libraries in the runtime base | Matching loader, ABI, versions, paths, and architecture of `.so` files |

A Go binary with `CGO_ENABLED=0` using only the standard library can usually run in `scratch`. That **does not mean** every Go program can disable cgo or needs no system data. Go apps using SQLite via cgo, native bindings, or libc-dependent code may require a different toolchain and runtime.

## 6. Hands-On Example: Building the Right Binary for amd64 and arm64

This experiment uses a minimal Go HTTP server to avoid dynamic library dependencies. We build for `linux/amd64` and `linux/arm64` via Buildx using a multi-stage Dockerfile. **To run each variant on a different-architecture host**, a matching native host or QEMU/emulation is still required.

Create the directory:

~~~text
multiarch-lab/
├── Dockerfile
├── go.mod
├── main.go
└── .dockerignore
~~~

`go.mod`:

~~~go
module example.com/multiarch-lab

go 1.24
~~~

`main.go`:

~~~go
package main

import (
    "context"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "runtime"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/info", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        fmt.Fprintf(w, "goos=%s goarch=%s\n", runtime.GOOS, runtime.GOARCH)
    })
    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    stop, cancelSignals := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer cancelSignals()
    shutdownDone := make(chan struct{})
    go func() {
        defer close(shutdownDone)
        <-stop.Done()
        ctx, cancel := context.WithTimeout(context.Background(), 7*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("shutdown: %v", err)
            _ = server.Close()
        }
    }()

    log.Println("listening on :8080")
    if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
        log.Printf("listen: %v", err)
        os.Exit(1)
    }
    <-shutdownDone
    log.Println("stopped")
}
~~~

The `/info` endpoint returns the compile-time constants `runtime.GOOS` and `runtime.GOARCH`. They report **the target of the running binary**, not a direct check of every host CPU feature. The application handles SIGTERM to support clean container shutdown.

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1

# Run Go compiler on the builder's platform.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

# BuildKit's automatic ARGs must be declared in the stage for RUN to read them.
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server .

# Put only the target binary into the final image.
FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
dist
bin
~~~

**Explanation:**

- `FROM --platform=$BUILDPLATFORM` runs the Go compiler stage on the builder's platform, avoiding emulating the compiler when the language supports cross-compilation.
- `TARGETOS` and `TARGETARCH` are supplied by BuildKit for the target platform. Redeclaring them via `ARG` inside the stage lets `RUN` shell commands read them.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH` compiles the **actual binary for the target**. Using `FROM --platform=$BUILDPLATFORM` without these two variables can accidentally copy a build-host binary into a different target image.
- `CGO_ENABLED=0` creates a binary without cgo for the example's pure Go program; this does not fit every project.
- The `scratch` runtime image has no shell, package manager, or libc. For this app, no dynamic libraries need copying; adding outbound HTTPS, timezones, or other runtime files requires further evaluation.
- `USER 10001:10001` enforces an unprivileged identity, even though `scratch` has no matching name entry in `/etc/passwd`.

### 6.1. Build and test one native platform

Example building `linux/amd64`:

~~~bash
docker buildx version
docker buildx ls
docker buildx build --platform linux/amd64 --progress=plain --load -t multiarch-lab:amd64 .
docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:amd64
~~~

If on an ARM64 host, this build can still cross-compile Go, yet running the `amd64` image locally requires an emulation-capable environment. If the host is actually x86-64 Linux, this is normally the native case.

Run on an `amd64`-capable host:

~~~bash
docker run -d --name multiarch-demo -p 127.0.0.1:8089:8080 multiarch-lab:amd64
docker logs --tail 20 multiarch-demo
~~~

In a browser or host terminal:

~~~bash
curl http://127.0.0.1:8089/info
~~~

Expected result:

~~~text
goos=linux goarch=amd64
~~~

Clean up only the test container:

~~~bash
docker stop multiarch-demo
docker rm multiarch-demo
~~~

On Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; use `curl.exe` when curl syntax is needed. A `scratch` image lacks `sh`, so do not use `docker exec -it multiarch-demo sh` to inspect; rely on HTTP endpoints, logs, and image metadata.

### 6.2. Build ARM64 separately, without necessarily running locally

~~~bash
docker buildx build --platform linux/arm64 --progress=plain --load -t multiarch-lab:arm64 .
docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:arm64
~~~

If the builder supports cross-compiling this example and exporting single-platform images to the image store, the build can succeed on an x86-64 host. However, `docker run multiarch-lab:arm64` on x86-64 **may not run** without QEMU/binfmt. Test the ARM64 image on a real ARM64 machine or a controlled emulation environment.

With certain drivers or Docker Engine image stores, `--load` only supports single-platform outputs. The two commands above create two separate tags for convenient testing. To output **one multi-platform tag**, build with multiple `--platform` values and `--push` to a registry when authorized, as shown next.

### 6.3. Publish a single tag with both platforms

Template for pipelines with a registry and push access:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --progress=plain --push -t registry.example.com/team/multiarch-lab:1 .
docker buildx imagetools inspect registry.example.com/team/multiarch-lab:1
~~~

`registry.example.com` is an illustrative name, not a preconfigured registry. Replace with an organization-approved registry; authenticate/authorize first, and follow policy for tags/digests and scanning workflows.

After pushing cleanly, Buildx can create an image index with `amd64` and `arm64` variants. In environments with provenance/SBOM attestations enabled, the index may contain extra descriptors for metadata; do not assume every descriptor is a runnable image. Inspect each manifest by `platform` and verify runtime execution.

## 7. Three Multi-Platform Strategies: How to Choose?

Buildx supports multiple build setups, with distinct pros and cons:

| Strategy | Mechanism | Best Suited For | Watch Out For |
| --- | --- | --- | --- |
| QEMU emulation | Emulates execution of programs from another architecture | Build steps lacking cross-compile support; small labs | CPU-intensive builds can be slow; emulation must be configured |
| Multiple native nodes | Builder has workers for each architecture | Large CI/CD needing speed and native testing | Managing nodes, toolchain versions, permissions, and consistency |
| Cross-compilation | Compiler runs on host, emits binary for target | Go, Rust/C toolchains with clear target support | Must match target ABI, shared libraries, and link dependencies |

### 7.1. QEMU/binfmt: not magic

On Linux, QEMU user-mode emulation paired with `binfmt_misc` can register handlers for cross-architecture binaries so commands run. Docker Desktop typically provides some emulation support, though capability and performance depend on version and configuration. Pure Linux Docker Engine may require host administrators to set up binfmt/QEMU separately.

Do not blindly run a `--privileged` container from the Internet to install binfmt on a corporate machine. If host configuration changes are needed, follow official documentation and operations team approval processes.

**If emulation is missing**, `docker pull --platform linux/arm64` can still succeed, yet running an ARM64 `ENTRYPOINT` on an x86-64 CPU can fail with `exec format error`. Conversely, even if QEMU works, application errors can still appear from wrong or missing runtime libraries; emulation only executes the right ISA, it does not fix ABI or missing data.

### 7.2. Native builds on multiple nodes

A builder with both `amd64` and `arm64` nodes can select the worker matching each build's platform. Native builds are usually advantageous when native dependencies or tests must evaluate real behavior. Yet to verify the entire system, the pipeline must still run appropriate tests on each node/platform, not merely build images.

In multi-node setups, workflows must control builder permissions, cache isolation, base image sources, and image digests; avoid letting package repository or toolchain differences cause outputs across platforms to diverge.

### 7.3. Cross-compile and BuildKit parameters

Common BuildKit platform variables:

| Variable | Meaning | Example |
| --- | --- | --- |
| `BUILDPLATFORM` | Platform executing the build stage | `linux/amd64` |
| `BUILDOS` / `BUILDARCH` | OS/architecture of the build platform | `linux` / `amd64` |
| `TARGETPLATFORM` | Platform requested for output | `linux/arm64` |
| `TARGETOS` / `TARGETARCH` | Target OS/architecture | `linux` / `arm64` |
| `TARGETVARIANT` | Target variant, if any | `v7` when targeting `linux/arm/v7` |

BuildKit provides automatic platform ARGs in the Dockerfile's global scope; to use values inside a stage's `RUN`, declare `ARG TARGETOS`, `ARG TARGETARCH`, etc. in that stage. Never infer the target from `uname -m`, because `uname` describes the executing environment (possibly the build host or emulated runtime), **not** what the compiler emitted.

Specifically, for `linux/arm/v7`, compilers/toolchains may also need the variant value (e.g., `GOARM` in Go) or a matching target triple. Do not assume `TARGETARCH=arm` alone distinguishes all 32-bit ARM generations.

## 8. Multi-Stage: Copying Wrong-Architecture Artifacts

This is an easy mistake when using `COPY --from` to optimize images:

~~~dockerfile
# ERROR-PRONE PATTERN — illustrative only.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

If an x86-64 builder builds `/out/server` as x86-64 by default while you build target `linux/arm64`, the final image can carry ARM64 metadata alongside an **x86-64 binary**. The failure surfaces only at runtime on ARM64: `exec format error`. Having `FROM --platform=$BUILDPLATFORM` in the Dockerfile **is not enough**; the compiler must be configured for the target.

Fix with:

~~~dockerfile
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server .
~~~

Place these lines **inside the build stage**, after `FROM`. With cgo or dynamic libraries, cross-compilation is trickier: compiler, sysroot, linker, and target libraries must match platform, libc, and ABI. Never copy a successfully cross-compiled binary and assume all required libraries exist in the runtime stage.

### 8.1. `COPY`ing cross-architecture files does not auto-convert them

Similarly, `COPY --from=builder /app/node_modules /app/node_modules` merely copies files; it **does not** recompile native addons for the runtime platform. If the builder runs `amd64` while the image runs `arm64`, `*.node` files can fail on `require()` or startup.

For Node.js:

- Separate pure JavaScript dependencies from native dependencies.
- Install/build native modules in a stage matching the runtime's platform/libc, or use package-supported cross-compilation mechanisms.
- Control Node ABI/version and lockfiles.
- Avoid reusing a single `node_modules` directory across all platforms or copying it from a macOS host into a Linux image.

For Java, bytecode is usually more portable across CPU architectures given a matching JVM, yet **JNI/native libraries** still depend on OS/arch/libc. For Python, `.whl` wheels carry platform tags and can include C extensions; for Rust/C/C++, artifacts depend on target triple, libc, loader, and linker. "Cross-platform language" does not mean "every built file is cross-platform."

## 9. System Libraries and Runtime Data in Minimal Images

After resolving CPU architecture, identify **which dependencies must genuinely exist in the final stage**. For example, a program making HTTPS calls may need a CA bundle; an app formatting named timezones needs zoneinfo; a dynamic binary needs the right loader and shared libraries.

| Dependency | Symptom When Missing | How to Design |
| --- | --- | --- |
| ELF loader | Executable file exists yet reports `no such file or directory` | Choose an ABI-compatible runtime base or appropriate static build |
| Shared library `.so` | `error while loading shared libraries` | Package exact versions/architectures via a trusted runtime base |
| glibc symbol version | `GLIBC_2.xx not found` | Build against a baseline compatible with runtime or update base |
| Musl/glibc compatibility | Addon/binary fails after switching Debian ↔ Alpine | Avoid unverified ABI mixing; build native deps for target runtime |
| CA certificates | HTTPS/TLS verification fails | Copy/install a managed trust store |
| TZ database / locales | Fails to load timezones, formatting errors | Include when genuinely required |
| `/etc/passwd` / `/etc/group` | User lookup fails even with valid numeric UID | Add appropriate account data or use a base that provides it |
| Cache/temp directories | `EACCES` or `ENOENT` on write | Create/set ownership or mount separately |
| Script interpreter | Script has shebang yet `/bin/sh`/`python` is absent | Choose an image with the interpreter or supply a proper executable |

### 9.1. Do not blindly copy libc files from the builder

Some people try to fix `no such file or directory` by copying a few `.so` files from the builder into a `scratch` runtime. That risks missing transitive dependencies, wrong loaders, broken symlinks, missing runtime data, or making security patching unmanageable. When an app needs dynamic libraries, using a compatible, maintained runtime base is usually safer and easier to maintain.

If an ultra-minimal image is strictly required, inspect the **dependency closure** with proper tools in a debug stage, test thoroughly, and maintain an update strategy for copied libraries. Security scanning and SBOM generation must run **per platform**, as bases and binaries differ and can harbor different dependencies/CVEs.

### 9.2. Alpine is not always optimal

Alpine is small, yet native modules requiring glibc or scripts relying on GNU utilities may fail. Debian slim or distroless images with matching runtime dependencies often yield more reliable results. Measure actual size, compatibility, and operational cost rather than picking `alpine` by name alone.

## 10. ENTRYPOINT Script Errors: Missing Shebang, CRLF, and Permissions

Not every `exec format error` is caused by the CPU. A Dockerfile might declare:

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
RUN chmod +x /start.sh
ENTRYPOINT ["/start.sh"]
~~~

If `start.sh` lacks a shebang (e.g., containing only `echo hello`), exec-form can cause the kernel to reject the executable format. Write the script properly:

~~~sh
#!/bin/sh
set -eu
echo "started"
exec sleep 60
~~~

`/bin/sh` must exist in the image. In `scratch`, this script **cannot run** without a shell, even after `chmod +x`.

Another pitfall when editing on Windows is `CRLF` line endings: the kernel may interpret the shebang as requesting interpreter `/bin/sh\r`, which does not exist. Thus `not found` or `bad interpreter` does not mean the script vanished.

**How to verify:** inspect the first bytes/line in a Linux environment with tools, normalize shell scripts to LF, and verify both shebang and execute bit. Never use `chmod 777` to fix architecture or shebang issues. If the Dockerfile intentionally invokes a shell, you can declare:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/start.sh"]
~~~

This requires `/bin/sh` to be present without needing the kernel to execute the script directly via shebang; it **does not** fix wrong-architecture binaries or runtimes missing interpreters.

### 10.1. Difference between shell-form and exec-form

~~~dockerfile
# Exec form: expected PID 1 is the application.
ENTRYPOINT ["/app/server"]

# Shell form: usually invoked via /bin/sh -c.
ENTRYPOINT /app/server
~~~

Shell form can hide certain errors by invoking via a shell, yet prevents SIGTERM from forwarding properly unless the wrapper uses `exec`. When resolving startup errors, inspect the signal/PID 1 model too; do not swap exec-form for shell-form merely to "make the error go away" without understanding the root cause.

## 11. Evidence-Based Diagnostic Workflow

Suppose a container fails with `exec format error` right after deploying to an ARM64 node. Proceed step by step:

~~~mermaid
flowchart TD
    A["Container fails on startup"] --> B["Capture exact error text and image ID"]
    B --> C["Check host/target platform"]
    C --> D["Inspect manifest/image OS + architecture"]
    D --> E["Inspect binary format / ELF Machine"]
    E --> F{"Binary matches target?"}
    F -->|No| G["Fix cross-compile/COPY --from; rebuild"]
    F -->|Yes| H{"Loader and shared libs present?"}
    H -->|No| I["Pick compatible runtime base or static link"]
    H -->|Yes| J["Check script shebang, permissions, CA, config"]
    G --> K["Run smoke test on target platform"]
    I --> K
    J --> K
~~~

**Step 1 — Capture evidence before removing the container:**

~~~bash
docker ps -a
docker logs --tail 100 my-app
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' my-app
docker inspect --format '{{.Image}} {{.Config.Image}}' my-app
~~~

If the container was never created due to pull/manifest errors, `docker inspect` will not find it. Read the logs of `docker run`, Compose, or the orchestrator instead. If the container was removed by `--rm`, do not guess from a failing inspect command.

**Step 2 — Determine Engine and image platforms:**

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image inspect --format '{{.Os}}/{{.Architecture}}' my-app:1
docker buildx imagetools inspect registry.example.com/team/my-app:1
~~~

Here `my-app:1` and the registry URL are examples; replace with real image/tag/digest. `imagetools` reads the referenced image's manifest/index, whereas `docker image inspect` displays local image metadata. **Image metadata can disagree with the binary inside**, so do not stop diagnosing here.

**Step 3 — Inspect the binary from a build stage or authorized debug image:**

~~~bash
file /out/server
readelf -h /out/server
readelf -l /out/server
readelf -d /out/server
~~~

These commands require an environment with `file` and `readelf` (which are **not** built-in Docker host commands on every OS). They verify ELF format, architecture, interpreter, and shared libraries. For Node native modules, inspect the `.node` files as well, not just the `node` executable.

**Step 4 — Test on real targets:** run smoke/integration tests on `amd64` and `arm64` respectively. Emulation helps development, yet performance and certain behaviors still require native testing in production.

### 11.1. Quick troubleshooting table

| Symptom | Likely Cause | Fix Direction |
| --- | --- | --- |
| `exec format error` only on ARM64 | `amd64` binary mistakenly copied into `arm64` runtime | Declare `TARGETOS`/`TARGETARCH`; check ELF and build for arm64 |
| Error running `docker run --platform linux/arm64` on x86-64 | Missing emulation/binfmt or image only has another platform | Check manifest, run on native ARM64, or configure controlled QEMU |
| `no such file or directory` even though binary exists | Missing loader or wrong interpreter path | `readelf -l`; use a compatible runtime base |
| `GLIBC_2.xx not found` | Binary needs newer glibc than runtime provides | Align baseline version or change runtime/base |
| `invalid ELF header` when loading `*.node` | Native addon ELF mismatches platform/ABI | Rebuild native module for exact OS/arch/Node ABI/libc |
| `Cannot find module` in runtime stage | Missing production dependencies copied | Verify module closure and install/copy steps |
| `permission denied` running `ENTRYPOINT` | Execute bit or path/LSM/mount disallows it | Check chmod, owner, `noexec` mount, and policy |
| Script works via `sh script.sh` yet exec-form fails | Missing shebang, CRLF, or missing interpreter | Add shebang, normalize to LF, check executable |
| `exec format error` on downloaded file | Downloaded HTML/error page instead of binary | Check checksum, content type, artifact origin |
| `exec format error` on `scratch` image | Binary is not a compatible Linux ELF or wrong architecture | Check compile output, `GOOS`/`GOARCH`, stage copy |
| Buildx build succeeds yet `docker run` cannot find image | Buildx did not load/push output per driver | `--load` single-platform or push then pull |
| Same tag behaves differently across nodes | Multi-platform manifest picks different image variant | Inspect each platform/digest, test each variant |
| Fast build passes yet clean build fails | Cache holds stale binary or cross-platform artifact reused wrongly | Check cache key/platform, test cold build and dependency sources |

## 12. CI/CD: Verifying Each Image Variant Before Release

A multi-platform build pipeline must distinguish **build success** from **runtime success**:

1. **Lock inputs:** appropriate base image, dependency lockfiles/checksums, toolchain version, and build args.
2. **Build per platform:** use Buildx and cross-compilers/native nodes; avoid mixing caches holding architecture-dependent artifacts.
3. **Inspect outputs:** image config OS/arch, ELF Machine, loader, and library requirements for every binary.
4. **Smoke test the exact architecture:** run HTTP endpoints/CLI commands on native runners or controlled emulation environments.
5. **Security scan per variant:** differing SBOMs/dependencies can yield different findings; control registry, secrets, and provenance.
6. **Push index and record digests:** store the image index digest along with per-platform digests for accurate traceability.
7. **Deploy and observe:** on heterogeneous nodes, verify image digests and container logs, monitor health/readiness, and roll back on errors.

### 12.1. Do not test only amd64 and claim arm64 works

Go cross-compilation with `CGO_ENABLED=0` reduces one class of dynamic library risks, yet does not eliminate hardware differences, endianness in certain other systems, concurrency bugs, native dependencies, or runtime data dependencies. For Node/Python/C++ with native extensions, per-platform smoke testing is even more critical.

In Docker Compose, a service using a multi-platform image:

~~~yaml
services:
  api:
    image: registry.example.com/team/multiarch-lab:1
    ports:
      - "127.0.0.1:8089:8080"
    restart: unless-stopped
~~~

Normally the Engine picks the variant matching the environment. Compose offers `platform:` to request a specific platform, yet **never use this flag to force an incompatible architecture onto a host without emulation**. In production, manage images by verified digests and deploy on supported platforms.

### 12.2. Compatibility does not replace security

An image that runs on both ARM64 and AMD64 can still have library vulnerabilities or contain build secrets. Multi-stage builds keep compilers/debuggers out of runtime, yet builder caches, logs, and separately exported images still require control. Never copy secrets from build stages into runtime; use BuildKit secret/SSH mounts when needed and protect artifacts per organizational permissions.

## 13. Practical Exercises and Completion Criteria

### Exercise A — Identifying wrong architecture

1. Run `docker info` and `docker buildx ls`, recording Engine and builder platforms.
2. Run `docker buildx imagetools inspect alpine:3.21` to inspect image variants served by the registry.
3. Explain why checking local metadata alone with `docker image inspect` is insufficient to conclude a tag lacks other architectures.
4. Distinguish `linux/arm/v7` from `linux/arm64`; explain why `--platform` only selects a variant and does not recompile binaries.

### Exercise B — Proper cross-compilation

1. Create `go.mod`, `main.go`, `.dockerignore`, and `Dockerfile` as in Section 6.
2. Build `multiarch-lab:amd64` and `multiarch-lab:arm64` separately with matching `--platform`.
3. Use `docker image inspect` to check OS/arch of both images; use `file`/`readelf` in a build/debug environment to verify ELF if available.
4. Run the build matching your host and call `/info`; if two native runners exist, test both.
5. Explain what breaks if you remove `GOOS=$TARGETOS GOARCH=$TARGETARCH` from the build step while keeping `FROM --platform=$BUILDPLATFORM` and building a target platform different from the builder.

### Exercise C — Distinguishing loader, libraries, and scripts

For the following three symptoms, state the data to inspect and the fix direction:

- `exec format error` when running a binary on ARM64.
- `no such file or directory` even though `/server` exists inside a `scratch` image.
- Script `/entrypoint.sh` runs under `sh /entrypoint.sh` yet fails when declared directly as an exec-form ENTRYPOINT.

In your answer, distinguish ELF Machine, interpreter path, glibc/musl, shebang/CRLF, and execute bit. Never treat `chmod 777` as a general solution.

### Exercise D — Packaging an app with native dependencies

Choose a Node.js app with a native addon, a Python app with a C extension, or Go using cgo:

1. Identify artifacts that must be compiled per platform and how to avoid copying the wrong one from the builder stage.
2. Select a libc/ABI-compatible runtime base; identify required shared libraries.
3. Describe how CI builds, smoke tests, scans, and publishes both `amd64` and `arm64`.
4. Explain why testing on the build machine or QEMU does not replace all native production testing.

### Cleaning up the lab environment

Remove only containers/images you created for this lesson after verifying they are no longer needed:

~~~bash
docker ps -a --filter name=multiarch-demo
docker image ls multiarch-lab
~~~

If you pushed images to a registry per the examples, removing local tags does not remove manifests/indexes or image blobs in the registry; manage cleanup via permissions and retention policies. Never run broad prune commands on shared environments.

**Completion criteria:** you can read platforms in manifests and image configs, determine the true architecture of an executable, distinguish `exec format error` from missing loaders/shared libraries, cross-compile Go properly with `TARGETOS`/`TARGETARCH`, identify `glibc`/`musl` and native module risks, and design a per-platform testing chain. These are essential capabilities for releasing multi-platform Docker images that run reliably and are verified across Docker Engine/Buildx/Compose.

### References

- [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Buildx build --platform](https://docs.docker.com/reference/cli/docker/buildx/build/#set-the-target-platforms-for-the-build---platform)
- [Docker: Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Dockerfile reference: automatic platform ARG](https://docs.docker.com/reference/dockerfile/#automatic-platform-args-in-the-global-scope)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: BuildKit overview](https://docs.docker.com/build/buildkit/)
- [Docker: Dockerfile best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker Compose: services platform](https://docs.docker.com/reference/compose-file/services/#platform)
- [OCI Image Specification: image index](https://github.com/opencontainers/image-spec/blob/main/image-index.md)
- [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html)
