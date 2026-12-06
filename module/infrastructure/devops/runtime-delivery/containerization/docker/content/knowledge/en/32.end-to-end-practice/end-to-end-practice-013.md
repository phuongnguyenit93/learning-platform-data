# Building and Testing an Image for Two CPU Architectures

## 1. Practice Scenario: One Image Name, Two Host Architectures

A development team builds an API on Linux `x86_64`, pushes the image to a registry, and then deploys it onto two server pools:

- One group of nodes running **x86-64/AMD64** CPUs.
- One group of nodes running **ARM64/AArch64** CPUs.

If the image contains only a binary compiled for AMD64, containers on ARM64 nodes fail to start with errors like `exec format error`. Conversely, building an ARM64 binary does not automatically prove the image carries valid metadata, the registry stores both variants, or the application was actually tested on a real ARM64 machine.

The goal of this exercise is to produce **a single image reference** published to a registry containing both:

- `linux/amd64` for Linux x86-64 machines.
- `linux/arm64` for Linux AArch64 machines.

You must then **verify with evidence** that each platform holds the right artifact and, when a matching runtime is available, run the app to verify OS, architecture, and HTTP behavior. A pipeline merely reporting `docker buildx build` succeeded **is insufficient** to conclude the image runs properly on both CPU architectures.

This is an **End-to-End Practice** lab in module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, connecting knowledge of Docker Engine, images/containers, networking, volumes, Dockerfiles, BuildKit, Compose, supply-chain security, build optimization, and deployment/operations troubleshooting.

### 1.1 Target Outcomes

After completing this lab, you will be able to:

1. Distinguish CPU architecture, OS, image platform, image index, and container runtime.
2. Inspect `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH` supplied by BuildKit.
3. Author a **multi-stage** Dockerfile whose build stage runs natively on the builder platform and cross-compiles a Go app for both AMD64 and ARM64.
4. Create a builder with `docker buildx`, inspecting drivers, workers, and platform support.
5. Build `linux/amd64` and `linux/arm64` individually and load each artifact into the local image store where appropriate.
6. Execute runtime smoke tests on **matching CPU architectures**, or explicitly note when running under emulation.
7. Build and push a **multi-platform image index** to a registry under a single image tag.
8. Inspect the image index, child manifests, and platform descriptors using `docker buildx imagetools inspect`.
9. Distinguish **index digest**, **platform manifest digest**, **config digest/local image ID**, and mutable image tags.
10. Structure CI pipelines to build, verify, and release images with provenance, secret, and cache controls.
11. Diagnose `exec format error`, missing emulators, unsupported builders, missing platforms in an image index, base images lacking ARM64 variants, and registry auth failures.
12. Record evidence and acceptance/rollback standards to reproduce a multi-architecture build cleanly.

### 1.2 A Successful Build Needs Three Levels of Evidence

| Level | Question | Evidence |
| --- | --- | --- |
| **Build** | Did BuildKit produce artifacts for both AMD64 and ARM64? | Clean build logs, outputs/manifest descriptors |
| **Publish/metadata** | Does the registry index point to both platform manifests? | `imagetools inspect` from the registry |
| **Runtime/behavior** | Does the binary execute and behave over HTTP as expected on each platform? | Smoke tests on native AMD64, native ARM64, or explicitly labeled emulation |

**Core rule:** to claim **"tested on real ARM64,"** you must present evidence from an actual ARM64 machine or runner. QEMU emulation is helpful, yet **never fully replaces** native platform testing — especially for code with native libraries, CPU-specific optimizations, or kernel dependencies.

## 2. Distinguishing CPU Architecture, OS, and Image Platform

### 2.1 A Platform Is More Than Just a CPU Name

Docker/OCI typically expresses platforms as:

```text
os/architecture[/variant]
```

Examples:

| Platform | Meaning |
| --- | --- |
| `linux/amd64` | Linux on x86-64 CPUs (commonly called x86_64/AMD64) |
| `linux/arm64` | Linux on 64-bit ARM CPUs (commonly called aarch64/AArch64) |
| `linux/arm/v7` | Linux on 32-bit ARM v7 variant; **distinct** from ARM64 |
| `windows/amd64` | Windows on x86-64; **distinct** from Linux/AMD64 |
| `linux/386` | Linux 32-bit x86; **distinct** from AMD64 |
| `linux/ppc64le` | Linux PowerPC little-endian; outside lab scope |

In this lab, target strictly **`linux/amd64` and `linux/arm64`**. Do not confuse ARM64 with ARMv7, and do not assume a macOS ARM64 host executes Linux ARM64 binaries outside a Linux container/VM layer.

### 2.2 Architecture Names Across Tools

A Linux host can report:

```bash
uname -m
```

Typically:

- `x86_64` maps to Docker platform architecture `amd64`.
- `aarch64` maps to Docker platform architecture `arm64`.

Do not rely on naive string substitution across arbitrary CPUs/OSes; inspect actual outputs and supported architectures. On Docker Desktop, Docker Engine runs inside a Linux VM; `uname -m` on your terminal host and the Engine/builder architecture may align locally, yet must never be assumed identical when targeting a remote context.

### 2.3 Image Metadata and Executables Must Agree

An image whose manifest claims `linux/arm64` yet packages an AMD64 binary is a **broken artifact**. Registries may accept the manifest and schedulers may pick it by descriptor, yet an ARM64 kernel cannot execute a native AMD64 binary.

Conversely, an image holding a valid ARM64 binary labeled under an `amd64` descriptor is a metadata defect breaking pulls and runs.

Verify all four simultaneously:

1. **Manifest/index platform** advertised by the registry.
2. **Executable architecture** via cross-compiler/toolchain or binary inspection.
3. **Runtime response** from the app executing on the native/emulated target.
4. **Compatibility** with the OS and any dynamic libraries.

### 2.4 ELF, ABI, and libc

On Linux, executables generally follow the ELF format, specifying machine type, ABI, and dynamic library/interpreter dependencies unless statically linked.

Common failure mode:

- Go cross-compiles cleanly to ARM64.
- The runtime image relies on an AMD64-only shared library.
- Running on ARM64 triggers loader/library errors or process crashes.

Here we use the **Go standard library**, compile with `CGO_ENABLED=0`, and package a static binary into `scratch` to remove libc dependencies and avoid cross-compiling C extensions. This is a **deliberate lab design choice**, not a universal recipe for Java, Node.js, Python, C/C++, or CGO-dependent apps.

### 2.5 CPU Architecture Is Not the Only Compatibility Dimension

A binary matching the target platform can still fail if it:

- Calls Linux syscalls unsupported by the host kernel.
- Uses newer CPU instruction extensions missing on the physical CPU.
- Depends on GPUs, accelerators, or device drivers.
- Needs dynamic libraries, CA certificates, or timezone data absent from the final image.
- Hits wrong network/mount permissions or UID rules.
- Triggers architecture-specific application bugs.

Thus a **multi-platform image** is a deployment prerequisite, not proof every production workload works seamlessly.

## 3. Image Index, Platform Manifests, and Layers: What Actually Gets Pushed?

### 3.1 A Tag Can Point to an Index Instead of a Single Image Manifest

```mermaid
flowchart TD
    TAG["registry.example.invalid/team/dualarch-app:lab-013"] --> INDEX["OCI image index / Docker manifest list"]
    INDEX --> A["Linux/amd64 image manifest"]
    INDEX --> B["Linux/arm64 image manifest"]
    A --> AC["AMD64 image config"]
    A --> AL["AMD64 layers"]
    B --> BC["ARM64 image config"]
    B --> BL["ARM64 layers"]
    INDEX -.-> AT["Optional provenance/SBOM attestations"]
```

An **image index** (or Docker manifest list) holds a list of child manifests annotated with platform metadata. Clients/daemons select the child manifest matching the requested platform, and each child manifest points to its own image config and layers.

When you run:

```bash
docker pull --platform linux/arm64 <approved-image-ref>
```

the client/daemon resolves the ARM64 variant from the image reference/index rather than silently converting an AMD64 binary into ARM64.

### 3.2 Three Easily Confused Digests

| Value | Identifies what? | Used for what? |
| --- | --- | --- |
| **Index digest** | Multi-platform manifest/attestation list | Pinning an entire multi-platform release |
| **Child manifest digest** | Specific image manifest for one platform | Verifying/pinning an exact architecture variant |
| **Config digest / local image ID** | Image config object (metadata, history, etc.) | Inspecting local images; typically **differs** from index digest |

A tag like `dualarch-app:lab-013` can be reassigned on the registry. A `sha256:...` digest identifies immutable content suitable for release records, rollbacks, and provenance checks.

**Never fabricate an example digest and treat it as a real artifact.** Every digest printed in prose below is a **placeholder** — obtain actual digests from your registry/Buildx after running real builds.

### 3.3 Extra Platform Descriptors for Provenance

When BuildKit/Buildx emits provenance or SBOM attestations, the published index can contain non-executable descriptors, sometimes listed with platform `unknown/unknown` depending on exporter/format.

If `imagetools inspect --raw` prints extra descriptors like this:

- Do not assume the index contains a third runnable architecture for your app.
- Inspect media types, annotations, and attestation roles separately from the two runnable `linux/amd64` and `linux/arm64` child manifests.
- Do not strip provenance merely to tidy up output lists.
- Record exporter/Buildx versions when comparing output across environments.

### 3.4 Why Publish a Unified Index?

Pushing separate tags like:

```text
team/app:amd64
team/app:arm64
```

forces every deployer to select tags manually and maintain separate mappings. Publishing a unified index at:

```text
team/app:release
```

lets each node pull its compatible platform automatically via registry metadata — **while still requiring that all variants come from the exact same source commit and release policy**.

Distinguish sharing **one tag** from having **one cross-CPU binary**: most compiled languages emit distinct binaries per architecture, and an image index binds those artifacts under one logical release.

## 4. Choosing a Build Strategy for AMD64 and ARM64

### 4.1 Three Main Approaches

| Approach | How it works | Pros | Limitations |
| --- | --- | --- | --- |
| **Cross compilation** | Compiler runs on build host, emitting target-arch binaries | Fast for Go/Rust/suitably set up C toolchains | Harder for native C/C++/CGO/complex build scripts |
| **Emulation** | Executes target-arch binaries via QEMU/binfmt on build host | Lets target-arch `RUN` steps work anywhere | Slower; does not fully match native behavior |
| **Native multi-node builders** | Buildx dispatches to real AMD64 and ARM64 workers | Best for native deps and performance tests | Requires extra hosts/runners, security, and management |

This lab chooses **Go cross-compilation** for fast reproducible builds without emulator overhead during compilation, while walking through native/emulated runtime testing and explaining when native workers become necessary.

### 4.2 Which Architecture Runs the Build Stage?

A Dockerfile can write:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
```

Meaning: the `golang` image for the **build stage** matches the builder worker's native platform. On a Linux/AMD64 builder, `RUN go build` runs natively on AMD64; on an ARM64 worker, it runs natively on ARM64.

Inside that build stage, pass compiler flags targeting **`TARGETOS` and `TARGETARCH`**:

```dockerfile
ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/app .
```

The `RUN` instruction executes **on the build platform**, while producing a binary for the **target platform**. You can thus build an ARM64 image on an AMD64 builder **without executing any ARM64 binary during build**.

### 4.3 `TARGETPLATFORM` and `BUILDPLATFORM` Serve Different Purposes

Suppose Buildx is invoked with:

```bash
docker buildx build --platform linux/amd64,linux/arm64 ...
```

On an AMD64 worker:

| Variable | During AMD64 build | During ARM64 build |
| --- | --- | --- |
| `BUILDPLATFORM` | `linux/amd64` | `linux/amd64` |
| `TARGETPLATFORM` | `linux/amd64` | `linux/arm64` |
| `TARGETOS` | `linux` | `linux` |
| `TARGETARCH` | `amd64` | `arm64` |

This **assumes an AMD64 worker**. With multi-node native builders, `BUILDPLATFORM` reflects whichever worker runs that leg. `TARGETVARIANT` matters for certain ARM sub-architectures; never hard-code ARM64 as `arm/v7`.

### 4.4 Declare Automatic Build Arguments in the Right Scope

BuildKit defines automatic platform arguments in global scope. To reference them inside a build stage, **redeclare `ARG` in that stage** per Dockerfile scoping rules:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION=dev
```

Never hard-code `TARGETARCH=amd64`, or even the `linux/arm64` build will compile an AMD64 binary. That mistake is worse than a failed build: an ARM64-tagged image **gets published** yet refuses to run.

### 4.5 Buildx Alone Does Not Mean Cross-Compiling

`docker buildx build --platform linux/arm64` asks the builder to output an ARM64 image. If your Dockerfile simply writes:

```dockerfile
FROM ubuntu:24.04
RUN apt-get update
```

then `RUN` in the ARM64 leg requires **QEMU emulation** on an AMD64 builder or a native ARM64 worker. Buildx cannot turn an ARM64 binary inside `RUN` into a native AMD64 command.

By contrast, using `FROM --platform=$BUILDPLATFORM` with a proper cross-compiler avoids emulation. **Always read every Dockerfile stage** before assuming QEMU/binfmt is required.

## 5. Lab Prerequisites, Safety Scope, and Acceptance Criteria

### 5.1 Prerequisites

- Docker Engine with BuildKit, Docker Buildx plugin, and Linux container mode.
- CLI access targeting a **dedicated lab Engine**, never a production Engine.
- Network access to pull `golang:1.25-alpine` from an authorized registry.
- Several GB of free disk space for base images, build caches, and dual artifacts.
- Terminal with Docker CLI and a POSIX shell for `$PWD` samples and scripts.
- `curl` on the test machine.
- An authorized test registry/repository with push permission **when executing the publish section**, over TLS using narrowly scoped credentials.
- For native runtime testing across both architectures: **one Linux AMD64 host and one Linux ARM64 host** (or explicitly mark emulation if testing the other platform under QEMU).

**Neither Docker Swarm nor Kubernetes is required** for this image-building lab; orchestrator deployment is discussed once the image is verified.

### 5.2 Never Target an Unverified Engine or Registry

Before any write operations:

```bash
docker context show
docker version
docker buildx version
docker info --format '{{.Name}} | {{.OSType}} | {{.Architecture}}'
```

Verify:

1. Docker context points to your intended test host/VM.
2. It is not a production daemon or an unexpected remote context.
3. Lab builder, image, and container names are free.
4. Registry namespace belongs strictly to the lab, never a live consumer tag.
5. Cleanup removes only **lab resources**, never running `docker system prune -a --volumes`.

Learners do not need to modify host `binfmt_misc` on **shared or production hosts**. Installing emulators on Linux requires host admin permission and coordination, as it alters host-wide kernel binfmt registrations.

### 5.3 Consistent Lab Naming

We use:

```text
Project:          dualarch-lab-013
Local tag amd64:  dualarch-lab-013:amd64
Local tag arm64:  dualarch-lab-013:arm64
Local run name:   dualarch-app-lab-013
Local host port:  127.0.0.1:18093
Builder name:     dualarch-builder-013
Remote example:   registry.example.invalid/team/dualarch-lab-013:lab-013
Platforms:        linux/amd64, linux/arm64
```

`registry.example.invalid` is an **unreachable placeholder**; never run publish commands against it verbatim. Replace it with an authorized registry and repository verified free of others' artifacts.

### 5.4 PASS/FAIL Criteria

| Check | PASS when | FAIL when |
| --- | --- | --- |
| Source | `go.mod`, `main.go`, `Dockerfile`, `.dockerignore` match lab | Missing files or secrets leaked into context |
| Standalone AMD64 build | Buildx outputs `linux/amd64` cleanly | Compiler targets wrong arch or output breaks |
| Standalone ARM64 build | Buildx outputs `linux/arm64` cleanly | ARM64 output fails or embeds wrong arch |
| Local metadata | `docker image inspect` confirms matching OS/arch per tag | Both tags accidentally hold AMD64 |
| AMD64 runtime | HTTP `/info` returns `goarch=amd64` on native AMD64 | Binary fails to start or wrong response |
| ARM64 runtime | HTTP `/info` returns `goarch=arm64` on native ARM64, or explicitly labeled emulated | Claimed "native PASS" without running on ARM64 |
| Registry index | Index holds child manifests for both platforms | Registry holds only one architecture |
| Source/release tracking | Exact commit/release tied to image digests | Unknown origin of artifacts |
| Security | Zero tokens in images/layers/logs; least-privilege push identity | Secrets leaked or production keys used |
| Cleanup | Only lab builder/containers/images removed after verifying ownership | Deleted others' caches or volumes |

## 6. Lab Repository Layout

Create in a **dedicated lab directory**, outside the learning-platform repo:

```text
dualarch-lab-013/
├── go.mod
├── main.go
├── Dockerfile
├── .dockerignore
└── .github/
    └── workflows/
        └── multiarch.yml      # Optional for CI/CD section
```

The first four files suffice for local builds and registry pushes. Add the CI workflow only if practicing pipelines on an authorized repository.

### 6.1 `go.mod`

```go
module example.com/dualarch-lab-013

go 1.25.0
```

The app uses strictly the **Go standard library**, requiring no third-party dependencies or `go.sum`. `go 1.25.0` requires a compatible Go toolchain. In production, pin base image digests, track supported Go versions, and enforce advisory/CVE policies rather than relying on floating tags.

### 6.2 Why the Go Standard Library?

- Built-in cross-compilation for `linux/amd64` and `linux/arm64`.
- `CGO_ENABLED=0` avoids C libc/native shared library dependencies on targets.
- Compact HTTP server is easy to smoke-test with `curl`.
- Putting the static binary into `scratch` illustrates minimal multi-stage size and reduced attack surface.
- Zero external dependency downloads during build keeps the focus cleanly on **architecture differences and image indexes**.

This does not suggest every production backend should be written in Go or run in `scratch`. Workloads needing CA bundles, libc, tzdata, native libs, or in-container diagnostics must pick appropriate runtime base images and dependencies.

## 7. Writing a Go App That Reports OS, Architecture, and Version

Create `main.go`:

```go
package main

import (
    "context"
    "encoding/json"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os/signal"
    "runtime"
    "sync/atomic"
    "syscall"
    "time"
)

// Injected at link time via -ldflags -X main.version=...
var version = "dev"

func main() {
    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()

    mux.HandleFunc("/live", func(w http.ResponseWriter, _ *http.Request) {
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("alive\n"))
    })

    mux.HandleFunc("/ready", func(w http.ResponseWriter, _ *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready\n"))
    })

    mux.HandleFunc("/info", func(w http.ResponseWriter, _ *http.Request) {
        w.Header().Set("Content-Type", "application/json")
        if err := json.NewEncoder(w).Encode(map[string]string{
            "goos":    runtime.GOOS,
            "goarch":  runtime.GOARCH,
            "version": version,
        }); err != nil {
            log.Printf("encode response: %v", err)
        }
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, _ *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintf(w, "dualarch-app version=%s os=%s arch=%s\n",
            version, runtime.GOOS, runtime.GOARCH)
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serverErr := make(chan error, 1)
    go func() {
        log.Printf("starting app version=%s platform=%s/%s",
            version, runtime.GOOS, runtime.GOARCH)
        serverErr <- srv.ListenAndServe()
    }()

    sigCtx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer stop()

    select {
    case err := <-serverErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("http server failed: %v", err)
        }
        return

    case <-sigCtx.Done():
        ready.Store(false)
        log.Printf("shutdown signal received")
        ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
        defer cancel()

        if err := srv.Shutdown(ctx); err != nil {
            log.Printf("graceful shutdown exceeded: %v", err)
            _ = srv.Close()
        }

        err := <-serverErr
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Printf("http server exit error: %v", err)
        }
        log.Printf("shutdown completed")
    }
}
```

### 7.1 Key App Features

- `runtime.GOARCH` reports the target architecture **the Go binary was compiled for**: `amd64` or `arm64`.
- `runtime.GOOS` reports the target OS, expected to be `linux` in this lab.
- `version` is embedded at link time to distinguish releases per platform.
- `/info` emits JSON so CI smoke tests don't have to scrape log text.
- `/ready` reflects whether the app is accepting traffic or draining.
- `SIGTERM` triggers graceful shutdown (this lab server has no DB or queue).
- `Addr: ":8080"` binds all interfaces inside the container on port 8080 so published ports reach it.
- `ReadHeaderTimeout` mitigates slow-header holds, though it is not a full HTTP hardening suite.

### 7.2 What `/info` Proves and Does Not Prove

If `/info` returns:

```json
{"goarch":"arm64","goos":"linux","version":"lab-013"}
```

the running process is **a Go binary compiled for ARM64**. Yet if run on an AMD64 host under QEMU, `/info` still prints `arm64`; **it does not prove execution on physical ARM64 silicon**. Record host/runner architecture and whether emulation was active separately.

Nor does `/info` prove an index/manifest was published cleanly — that requires `imagetools inspect`.

### 7.3 Keeping Lab Scope Focused

The app intentionally avoids:

- Writing to volumes.
- Requiring DBs, queues, external APIs, or secrets.
- Native C/CGO calls.
- Admin endpoints.
- Complex background workers.

Isolating variables keeps focus on Dockerfiles, BuildKit, image metadata, and CPU architectures. Production deployments must layer auth, observability, dependency checks, security policies, and controlled rollouts on top.

## 8. Multi-Stage Dockerfile With `BUILDPLATFORM` and `TARGETARCH`

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Build stage always runs using the builder worker's native Go toolchain.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

WORKDIR /src

COPY go.mod ./
COPY main.go ./

# BuildKit defines automatic target platform variables in global scope.
# Redeclare ARG inside the stage to consume them.
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION=lab-013

# Disable CGO in this lab to avoid cross-linking native libraries.
ENV CGO_ENABLED=0

RUN GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build \
    -trimpath \
    -ldflags="-s -w -X main.version=$APP_VERSION" \
    -o /out/app \
    .

# Final image omits compiler, shell, and source code.
FROM scratch

COPY --from=build /out/app /app

# Unprivileged numeric UID/GID; works cleanly in scratch.
USER 65532:65532
EXPOSE 8080

ENTRYPOINT ["/app"]
```

### 8.1 Role and Pitfall of Each Instruction

| Instruction | Role | Pitfall |
| --- | --- | --- |
| `# syntax=docker/dockerfile:1` | Selects BuildKit Dockerfile frontend | Frontend image/version still governed by policy |
| `FROM --platform=$BUILDPLATFORM` | Runs Go compiler natively on builder worker | Omitting may require emulation for ARM64 `RUN` |
| `COPY go.mod` | Supplies module metadata | Build fails if missing |
| `COPY main.go` | Supplies source code | Edits invalidate subsequent layers |
| `ARG TARGETOS TARGETARCH` | Receives target platform for compiler | Omitting can silently compile for build host |
| `CGO_ENABLED=0` | Enables static cross-compilation | Unsuitable for code requiring CGO |
| `GOOS/GOARCH` | Sets target OS/CPU for binary | Must match final image platform |
| `-trimpath` | Strips local build paths | Does not guarantee bit-for-bit reproducibility alone |
| `-ldflags` | Strips debug symbols and embeds version | Never use to inject secrets |
| `FROM scratch` | Ultra-minimal runtime base | Lacks shell, package manager, and CA bundle by default |
| `USER 65532:65532` | Runs non-root | Requires proper ownership if writing to mounts |
| `EXPOSE 8080` | Container port metadata | Does not publish host port |
| `ENTRYPOINT` exec form | Launches binary directly, forwards SIGTERM | Wrong binary arch fails on exec |

### 8.2 Why Never Pin `--platform=$BUILDPLATFORM` on the Final Stage?

The final stage:

```dockerfile
FROM scratch
```

is evaluated by BuildKit under each build's **target platform**, labeling AMD64 and ARM64 outputs correctly. Writing:

```dockerfile
# WRONG for emitting TARGETPLATFORM-specific image metadata.
FROM --platform=$BUILDPLATFORM scratch
```

risks stamping final ARM64 images with build-host platform metadata despite holding a cross-compiled ARM64 binary. Never pin `BUILDPLATFORM` on the final stage here.

### 8.3 Why Can `scratch` Execute Here?

Because Go compiled with `CGO_ENABLED=0` using only standard library calls needs zero shared libraries, and `/app` retains executable permissions, the Linux kernel runs the ELF binary directly on matching CPUs.

However, `scratch` **lacks**:

- `/bin/sh`, `bash`, `curl`, `wget`.
- OS utilities and package managers.
- Default `/etc/passwd` or `/etc/group`.
- CA root certificates or timezone data unless explicitly copied.
- Distribution shared libraries.

Consequently, `docker exec <container> sh` fails not because the app crashed, but because no shell exists. Inspect via **HTTP endpoints, logs, `docker inspect`, or external tooling**. Production apps making outbound HTTPS calls must bundle CA certificates or use an approved distroless/runtime base image.

### 8.4 Avoid Common Multi-Platform Build Mistakes

Simply writing:

```dockerfile
FROM golang:1.25-alpine AS build
RUN go build -o /out/app .
```

and running `--platform linux/amd64,linux/arm64` pulls the target base image per architecture and executes `RUN` under each target arch — forcing QEMU emulation for the ARM64 build on an AMD64-only builder.

Our `BUILDPLATFORM + TARGETOS/TARGETARCH` pattern deliberately **cross-compiles** to avoid QEMU during build. Other ecosystems (Java, Node.js, Python with native extensions) differ and may need native workers, emulation, or per-arch wheels/artifacts.

## 9. `.dockerignore` to Keep Context Clean and Safe

Create `.dockerignore`:

```dockerignore
.git
.github
.env
.env.*
secrets/
backups/
tmp/
dist/
*.pem
*.key
*.log
Dockerfile.local
compose.override.yaml
```

### 9.1 Why Does Even a Tiny Lab Need `.dockerignore`?

BuildKit reads build context files referenced in the Dockerfile. Including:

- Huge `.git` histories.
- Logs and test artifacts.
- `.env` files holding tokens.
- SSH keys or private certificates.
- Local binaries compiled for another architecture.

hurts build speed, cache stability, and security posture. Never place secrets in the build context; use BuildKit secret mounts with an explicit threat model when credentials are genuinely required.

### 9.2 Never Pass Tokens via Docker Build `ARG`

`APP_VERSION=lab-013` is a **non-sensitive** version tag. Never put registry passwords or API keys in its place — `ARG`, `ENV`, image history, and provenance can retain or expose build-time inputs.

This lab needs no secrets. When private dependencies are needed elsewhere, mount credentials cleanly with `RUN --mount=type=secret` or SSH mounts under least privilege, keeping in mind untrusted Dockerfiles can still read mounted secrets during execution.

### 9.3 Source Consistency Matters Across Both Architectures

Both `amd64` and `arm64` variants must come from **the exact same source commit and logical release**. Never compile AMD64 today, edit code tomorrow, and attach ARM64 to the same release tag without version/provenance tracking.

Clean CI freezes commit SHA, Dockerfile, toolchain, lockfiles, and build arguments before emitting both variants.

## 10. Verify Docker Engine and Create a Dedicated Lab Buildx Builder

### 10.1 Preflight on the Lab Engine

```bash
docker context show
docker version
docker buildx version
docker info --format '{{.Name}} | {{.OSType}} | {{.Architecture}}'
docker buildx ls
```

Proceed only once confirmed the context and Engine belong to your authorized lab. Laptops often hold multiple contexts; pointing to a remote Engine creates builders and images remotely.

### 10.2 Why Use the `docker-container` Driver?

Buildx supports multiple builder drivers. `docker-container` runs the BuildKit daemon inside an Engine-managed container, unlocking flexible multi-platform build, caching, and export options across setups.

Create a builder **strictly on the lab daemon**:

```bash
docker buildx create \
  --name dualarch-builder-013 \
  --driver docker-container \
  --use

docker buildx inspect --bootstrap
```

`--bootstrap` initializes the builder container (pulling the BuildKit image if absent). Treat builders as build infrastructure holding caches and consuming disk, CPU, and RAM on the daemon.

**If `dualarch-builder-013` already exists, never delete it automatically**: check ownership and Engine state before reusing or picking another name.

### 10.3 Builder Platforms vs Worker Architecture

`docker buildx inspect --bootstrap` lists platforms supported by the builder/workers. However:

- Listed platforms may rely on QEMU/binfmt.
- Our Go Dockerfile compiles natively on the build stage worker.
- Being able to **build** a platform image and being able to **execute** that binary natively are two separate things.
- Build hosts and deployment runtimes frequently differ.
- Never assume native ARM64 silicon exists just because `linux/arm64` appears in `buildx inspect`.

If a builder lacks support for a target, inspect toolchain, BuildKit, driver, and Dockerfile design before installing host emulators.

### 10.4 Avoid Overwriting Your Team's Default Builder

`--use` switches the active builder in the CLI context. While handy in an isolated lab, on shared machines it can surprise subsequent jobs.

In shared environments, specify the builder explicitly:

```bash
docker buildx build --builder dualarch-builder-013 ...
```

rather than relying solely on the active default. Afterward, switch back to your original builder and never delete another job's builder.

## 11. Lab A — Build `linux/amd64` Individually and Inspect Metadata

### 11.1 Build One Platform and Load Into the Local Store

Inside the directory holding `Dockerfile`, `go.mod`, `main.go`, and `.dockerignore`:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64 \
  --build-arg APP_VERSION=lab-013 \
  --tag dualarch-lab-013:amd64 \
  --load \
  .
```

Flags explained:

- `--builder` picks the lab BuildKit builder.
- `--platform linux/amd64` requests strictly the AMD64 artifact.
- `--build-arg APP_VERSION` embeds the non-sensitive version string.
- `--tag` assigns an architecture-specific local tag.
- `--load` exports the **single-platform output** into the target Engine's local image store (as supported by driver).
- `.` passes the current build context.

On an AMD64 builder, the native Go compiler creates an AMD64 binary. Even on an ARM64 builder, Go cross-compiles cleanly to AMD64 with this Dockerfile.

### 11.2 Inspect the Local Image

```bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:amd64
```

Expected **structure**:

```text
linux/amd64 sha256:<local-config-digest>
```

That digest is purely illustrative, not a live ID. If inspect reports `linux/arm64` or fails to locate the image, stop and debug Buildx output, builder context, and `--load` rather than claiming AMD64 PASS.

### 11.3 Run a Smoke Test on an Actual AMD64 Host

On an **Engine running native Linux AMD64** with `127.0.0.1:18093` free:

```bash
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/amd64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:amd64

curl -fsS http://127.0.0.1:18093/live
curl -fsS http://127.0.0.1:18093/ready
curl -fsS http://127.0.0.1:18093/info
```

Expect `/info` to return:

```json
{"goarch":"amd64","goos":"linux","version":"lab-013"}
```

On an ARM64 Engine, running that container requires AMD64 emulation. **Never label this "native AMD64"** unless the host actually runs AMD64 silicon; instead run on an AMD64 runner or clearly label it emulated.

### 11.4 Why Include These Three Hardening Flags?

- `--read-only`: mounts the root filesystem read-only since our lab app never writes files.
- `--cap-drop ALL`: drops unnecessary Linux capabilities.
- `--security-opt no-new-privileges`: blocks gaining privileges via exec.

They shrink exposure for this lab HTTP service without providing an absolute sandbox. Production apps needing writable temp/cache directories must provision bounded tmpfs/volumes and matching UID/GID ownership. Never add `--privileged` to "fix" an architecture mismatch.

### 11.5 Verify the Running Container Uses the Right Image

```bash
docker inspect \
  --format '{{.Image}} {{.State.Status}} {{.State.ExitCode}}' \
  dualarch-app-lab-013

docker logs --tail 30 dualarch-app-lab-013
```

`docker inspect .Image` reports the local image config digest; it **does not equal a registry index digest**. Application logs can record platform/version, yet logs alone never substitute for metadata inspection and live client checks.

### 11.6 Clean Up Only the AMD64 Lab Container

```bash
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

Stop/remove strictly the container **you created**. Keep the images/caches for now while continuing subsequent checks.

## 12. Lab B — Build `linux/arm64` Individually Without Misreading Emulation

### 12.1 Build the ARM64 Variant From the Same Source

On the **same builder and source commit**:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/arm64 \
  --build-arg APP_VERSION=lab-013 \
  --tag dualarch-lab-013:arm64 \
  --load \
  .
```

Using `FROM --platform=$BUILDPLATFORM` and Go `GOOS/GOARCH`, even an AMD64 worker runs the Go compiler natively on AMD64 to emit a **Linux ARM64 binary**.

**Key point:** a passing build does not prove the ARM64 container executes cleanly on real ARM64 CPUs. It validates only building and loading the single-platform artifact; runtime behavior requires dedicated execution checks.

### 12.2 Compare Metadata Between Both Local Images

```bash
docker image inspect \
  --format '{{.RepoTags}} {{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:amd64

docker image inspect \
  --format '{{.RepoTags}} {{.Os}}/{{.Architecture}} {{.Id}}' \
  dualarch-lab-013:arm64
```

**Illustrative** sample output:

```text
[dualarch-lab-013:amd64] linux/amd64 sha256:<amd64-config-id>
[dualarch-lab-013:arm64] linux/arm64 sha256:<arm64-config-id>
```

Image IDs differ because compiled binaries and architecture metadata differ — though purely data layers can be shared/deduplicated across variants where content matches.

### 12.3 If an Actual Native ARM64 Host Is Available

On an **authorized Linux ARM64 Engine** holding the ARM64 image (built locally or pulled from registry):

```bash
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/arm64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:arm64

curl -fsS http://127.0.0.1:18093/info
```

Expected:

```json
{"goarch":"arm64","goos":"linux","version":"lab-013"}
```

**Label it native ARM64 PASS only** when run on a real Linux ARM64 Engine/runner with host architecture evidence. With a remote ARM64 context, `127.0.0.1:18093` binds **the remote daemon host's loopback**, not your CLI workstation.

### 12.4 If Only an AMD64 Host Is Available: Emulated Runtime Test

On Docker Desktop or a Linux Engine configured with **QEMU/binfmt ARM64 support**, test the ARM64 image:

```bash
# Run only on a lab host with emulation support and free port.
docker run --rm \
  --name dualarch-arm64-emulated-lab-013 \
  --platform linux/arm64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  dualarch-lab-013:arm64
```

From a **second terminal**:

```bash
curl -fsS http://127.0.0.1:18093/info
```

Under working emulation, `goarch` returns `arm64`. Keep clear this is **ARM64 emulated runtime**, not native ARM64, and can diverge significantly in performance, timing, syscall behavior, and CPU instructions.

If `exec format error` occurs, inspect before blaming the binary:

1. Does image metadata list `linux/arm64`?
2. Does the host have an ARM64 CPU?
3. On AMD64 hosts, are binfmt/QEMU properly registered?
4. Is the binary inside the image genuinely ARM64?
5. Is your Docker context targeting a different daemon?

### 12.5 Note on Installing QEMU/binfmt on Linux Hosts

Some guides run privileged helper containers to register `binfmt_misc` on the host. That modifies **kernel-level emulation registrations** host-wide and requires elevated privileges.

**This lab neither requires nor recommends running privileged emulator setup on shared hosts/runners.** Instead:

- Prefer native ARM64 runners or platforms like Docker Desktop that already support it.
- Allow admins to configure it only on **dedicated lab VMs** per policy.
- Assess impact on sibling builds and processes.
- Pin helper image digests/versions from a supply-chain standpoint.
- Never equate QEMU runs with native ARM64 regression coverage.

### 12.6 Why Can We Build ARM64 Without Running ARM64?

```mermaid
flowchart LR
    SRC["Shared Go source"] --> BUILDER["AMD64 BuildKit worker\nAMD64 Go compiler"]
    BUILDER --> A["GOARCH=amd64\nAMD64 ELF"]
    BUILDER --> B["GOARCH=arm64\nARM64 ELF"]
    A --> IA["Image linux/amd64"]
    B --> IB["Image linux/arm64"]
    IB --> TEST{"ARM64 runtime available?"}
    TEST -->|"Native ARM64"| PASS["Native smoke test"]
    TEST -->|"AMD64 + QEMU"| EMU["Emulated smoke test"]
    TEST -->|"No"| BLOCK["Cannot verify ARM64 runtime yet"]
```

That is **cross-compilation**, not **emulation**. Only runtime tests need target CPUs or emulators — unless the Dockerfile adds target-stage steps like `RUN /out/app` executing an ARM64 binary during build on an AMD64 worker.

### 12.7 Clean Up the ARM64 Lab Container

On the Engine where you ran the runtime check, stop/remove strictly your lab container if still present:

```bash
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

If started with `--rm` in the foreground, exiting already removed it. Never delete unrelated containers merely for colliding ports; verify names and ownership first.

## 13. Lab C — Build and Push a Multi-Platform Image Index

### 13.1 Why `--load` and `--push` Differ

With a `docker-container` builder:

- `--load`: imports the output image into the local Engine image store where supported; **single-platform images** work most consistently.
- `--push`: uploads manifests, layers, and an optional **multi-platform image index** straight to a **registry**.
- Multi-platform `--load` depends on store/driver capabilities: **the classic Docker image store cannot load a multi-platform index across many setups**, whereas newer containerd image stores behave differently; never assume two-platform `--load` works universally.
- Without specifying `--load` or `--push` on a `docker-container` builder, artifacts remain in builder cache and won't show up as runnable local images.

Hence our publish workflow uses **`--push` to a lab registry** so the index can be inspected directly as consumers see it.

### 13.2 Pick a Real Image Reference and Authenticate

Sample reference:

```text
registry.example.invalid/team/dualarch-lab-013:lab-013
```

`registry.example.invalid` is a placeholder; swap it for an authorized test registry with TLS, valid credentials, and an isolated repo.

Preflight checklist:

1. Confirm registry hostname and repo permissions.
2. Confirm tag `lab-013` is not used by any active release.
3. Ensure CI/registry credentials grant **push only to that test repo**, never full registry admin.
4. Confirm the registry supports OCI image indexes / Docker manifest lists.
5. Plan network/firewall access and retention so the index and child manifests persist.
6. Keep secrets out of images and logs.

Example syntax with an authorized lab registry:

```bash
# Replace IMAGE_REF with a registry/repo you own and have permission to use.
IMAGE_REF="registry.example.invalid/team/dualarch-lab-013:lab-013"

# Illustrative login; use your secret provider/CLI securely
# without writing raw passwords into command history.
docker login registry.example.invalid
```

Exact `docker login` mechanisms vary across registries and CI; prefer short-lived tokens passed over stdin or credential helpers rather than hard-coding tokens in Dockerfiles, docs, or CI logs.

### 13.3 Build Both Platforms in One Command

After setting a real `IMAGE_REF` and logging in:

```bash
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64,linux/arm64 \
  --build-arg APP_VERSION=lab-013 \
  --tag "$IMAGE_REF" \
  --push \
  .
```

**Never run with placeholder domains.** Using our Dockerfile, BuildKit builds both variants:

- AMD64: `GOARCH=amd64` binary under `linux/amd64` image descriptor.
- ARM64: `GOARCH=arm64` binary under `linux/arm64` image descriptor.

Buildx pushes both child manifests/layers and publishes a combined index to the registry. Depending on builder defaults/settings, provenance/attestation descriptors may accompany them.

### 13.4 Record Source and Image References

Minimal lab release record:

```text
source_commit: <git commit or lab snapshot identifier>
dockerfile: <reviewed Dockerfile version>
go_toolchain: golang:1.25-alpine (lab; pin digest in production)
buildx_builder: dualarch-builder-013
build_platform: <actual worker architecture>
target_platforms: linux/amd64,linux/arm64
app_version: lab-013
image_ref: <actual registry ref>
image_index_digest: <from registry inspection>
amd64_child_manifest_digest: <from index>
arm64_child_manifest_digest: <from index>
test_amd64_native: <PASS/FAIL/NOT_RUN>
test_arm64_native: <PASS/FAIL/NOT_RUN>
test_arm64_emulated: <PASS/FAIL/NOT_RUN>
```

Never mark native ARM64 `PASS` if tested solely via QEMU, even when `/info` returns `arm64`. Keep host/OS/architecture facts honest per test leg.

## 14. Lab D — Inspect the Image Index and Both Child Manifests on the Registry

### 14.1 Inspect Immediately After Pushing

```bash
# IMAGE_REF points to your real lab registry reference.
docker buildx imagetools inspect "$IMAGE_REF"
```

Valid output must show both platform entries:

```text
linux/amd64
linux/arm64
```

Actual output also lists media types, manifests, digests, annotations, and potentially provenance descriptors. **Avoid brittle string assertions on formatting**, as Buildx versions vary formatting slightly.

### 14.2 Inspect the Raw OCI Index / Manifest List

```bash
docker buildx imagetools inspect --raw "$IMAGE_REF"
```

When returning an **index**, JSON contains media types and a `manifests` array. **Abbreviated illustrative structure**:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<amd64-child-manifest-digest>",
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<arm64-child-manifest-digest>",
      "platform": {"os": "linux", "architecture": "arm64"}
    }
  ]
}
```

These digests are placeholders, not pullable JSON. Registries may emit **Docker manifest list media types** instead of OCI indexes, and attestation descriptors may appear alongside. Validate **real platform descriptors and manifest entries** rather than expecting identical media type strings.

### 14.3 Fields to Verify

- `schemaVersion: 2` present per spec.
- Root object is an **index/manifest list** for the multi-platform release.
- At least **one runnable image manifest** for `linux/amd64`.
- At least **one runnable image manifest** for `linux/arm64`.
- Valid `sha256:...` digests on every child manifest.
- Tag wasn't overwritten with a single-platform manifest by another job.
- Nodes/runners have permissions to pull child manifests and layers.
- Any non-runnable provenance entries are clearly separated from runnable platforms.

Never accept `imagetools inspect` showing only `linux/amd64` as "multi-arch."

### 14.4 Deploy Using Digests Instead of Mutable Tags

Once the registry returns the **real index digest**, production deploys should reference:

```text
registry.example.invalid/team/dualarch-lab-013@sha256:<actual-index-digest>
```

Deploying by index digest lets heterogeneous nodes pull their matching child manifests cleanly — **after** verifying both platforms, compatibility, and registry reachability beforehand.

Keep both the **index digest** and **child digests** in release records. Recording tag `lab-013` alone is unsafe whenever tags can move.

### 14.5 Why `docker image inspect` Cannot Replace `imagetools inspect`

`docker image inspect dualarch-lab-013:amd64` inspects image metadata inside a **local daemon**. It does not prove a remote registry tag holds an index covering both platforms.

`imagetools inspect "$IMAGE_REF"` reads **registry reference metadata**. It does not prove binaries inside child manifests actually run on physical CPUs.

They inspect **different objects**, and acceptance needs both.

### 14.6 Test Platform-Specific Pulls on Matching Engines

On an **authorized AMD64 Engine**:

```bash
docker pull --platform linux/amd64 "$IMAGE_REF"

docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  "$IMAGE_REF"
```

On an **authorized ARM64 Engine**:

```bash
docker pull --platform linux/arm64 "$IMAGE_REF"

docker image inspect \
  --format '{{.Os}}/{{.Architecture}} {{.Id}}' \
  "$IMAGE_REF"
```

Running on **two separate daemons** pulls each daemon's platform-specific variant under the tag. Pulling both architectures sequentially **under the same tag onto one classic local store** overwrites the local tag pointer, making a single final inspect inspect only the second pull. Test across **independent daemons/contexts** or inspect the registry index directly.

## 15. Lab E — Native Runtime Verification on Both CPU Architectures

### 15.1 Why Runtime Tests Cannot Be Replaced by an Image Index

An index can declare valid platforms while binaries still break. Smoke tests answer:

- Does the container start cleanly, or hit `exec format error`?
- Does the app bind the expected container port and interfaces?
- Do `/live` and `/ready` respond properly?
- Does `/info` return matching `goarch` and `goos`?
- Does the binary carry the right version/release?
- Does the process run non-root without writing to rootfs?
- Does `SIGTERM` exit gracefully?
- Do logs reveal any platform-specific errors?

### 15.2 Runner Matrix

| Test | Required Engine | Image variant | Evidence |
| --- | --- | --- | --- |
| Native AMD64 | Linux AMD64 worker/VM | `linux/amd64` | `uname -m` = x86_64, `/info goarch=amd64` |
| Native ARM64 | Linux ARM64 worker/VM | `linux/arm64` | `uname -m` = aarch64, `/info goarch=arm64` |
| Emulated ARM64 | Linux AMD64 + QEMU/binfmt | `linux/arm64` | Marked **EMULATED**, never substitutes for native sign-off |
| Emulated AMD64 | Linux ARM64 + QEMU/binfmt | `linux/amd64` | Marked **EMULATED** |
| Registry inspection | Any client with registry access | Image index | Two valid child manifests |

### 15.3 Runtime Procedure on Each Native Host

Run on **each native Engine independently**, after pulling that host's platform from the registry:

```bash
# Example on an AMD64 host: change --platform on an ARM64 host.
docker run -d \
  --name dualarch-app-lab-013 \
  --platform linux/amd64 \
  -p 127.0.0.1:18093:8080 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  "$IMAGE_REF"

curl -fsS http://127.0.0.1:18093/live
curl -fsS http://127.0.0.1:18093/ready
curl -fsS http://127.0.0.1:18093/info

docker logs --tail=40 dualarch-app-lab-013
```

On an ARM64 host, use `--platform linux/arm64` and verify `goarch=arm64`. Execute `curl` from the **exact Engine host/network** matching your context; on remote daemons, terminal `localhost` differs from remote host loopback.

### 15.4 Simple Automated Response Check Without `jq`

After ensuring endpoint reachability:

```bash
# On a native AMD64 host:
curl -fsS http://127.0.0.1:18093/info \
  | grep -F '"goarch":"amd64"'

# On a native ARM64 host:
curl -fsS http://127.0.0.1:18093/info \
  | grep -F '"goarch":"arm64"'
```

**Run only the check matching the actual host** — do not expect both to pass on one runtime. Go's JSON encoding details can vary across changes; production CI should parse JSON structurally and assert `version` and `goos` too.

### 15.5 Verify the Running Container's Exact Image

```bash
docker inspect \
  --format '{{.Config.Image}} {{.Image}} {{.State.Status}} {{.State.Running}}' \
  dualarch-app-lab-013
```

Match the image reference and local config digest against your release record and registry manifest/index. Never test an old cached container and mark a fresh release verified.

### 15.6 Test Graceful Stop / Shutdown

```bash
docker stop --timeout 30 dualarch-app-lab-013
docker logs --tail=50 dualarch-app-lab-013
docker inspect \
  --format '{{.State.Status}} {{.State.ExitCode}}' \
  dualarch-app-lab-013
```

Because the Go app handles `SIGTERM` via `http.Server.Shutdown`, idle stops quickly with `shutdown completed`. This is a lifecycle smoke test, not proof of high-load connection draining.

Once confirmed on your exact lab container:

```bash
docker rm dualarch-app-lab-013
```

Never stop/remove production containers solely to inspect `SIGTERM` logs.

### 15.7 Honest Status Reporting

Sample report:

```text
AMD64 build                  PASS
ARM64 build                  PASS
Registry index contains both PASS
AMD64 native runtime         PASS
ARM64 native runtime         NOT_RUN
ARM64 emulated runtime       PASS
Release ready for ARM64      NO (needs native ARM64 test)
```

This **illustrates honest reporting**, not results from running the lab yourself. A pipeline can legitimately mark **BUILD/PUBLISH PASS** while still marking **RELEASE BLOCKED** due to missing native ARM64 validation.

## 16. Debugging Architecture-Specific Failures Cleanly

### 16.1 `exec format error`

Symptom:

```text
exec /app: exec format error
```

Likely causes:

- ARM64 binary launched natively on AMD64 without emulation (or vice versa).
- AMD64 binary accidentally packaged under an ARM64 manifest.
- Dockerfile compiled for build host instead of `TARGETARCH`.
- `ENTRYPOINT` script has bad shebang, CRLF line endings, or missing interpreter.
- Registry/daemon pulled wrong platform/tag.
- Binary is not a valid Linux ELF executable.

**Runbook:**

1. `docker image inspect`: check local image OS/architecture.
2. `imagetools inspect`: verify registry child manifests.
3. `docker context show`: verify the active daemon.
4. `uname -m` on actual host (or remote daemon host info).
5. Verify Dockerfile `ARG TARGETARCH` and `GOARCH=$TARGETARCH`.
6. For cross-CPU runs, check binfmt/QEMU registration or switch to a native runner.
7. Rebuild cleanly from verified sources — never add `--privileged` trying to force a wrong binary to run.

### 16.2 `no matching manifest for linux/arm64`

Symptom:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

The registry reference likely holds **AMD64 only**. Check:

```bash
docker buildx imagetools inspect "$IMAGE_REF"
```

If ARM64 is missing:

- Did the build pass `--platform linux/amd64,linux/arm64`?
- Did `--push` target the right repository and tag?
- Did another pipeline overwrite the tag with a single-platform push?
- Does a build stage or runtime base image lack ARM64 support?
- Does the registry support multi-platform indexes?

Never "fix" this by removing `--platform` on an ARM64 node if doing so pulls an incompatible variant.

### 16.3 Base Image Lacks an ARM64 Variant

Example:

```text
failed to solve: ... no match for platform in manifest
```

One `FROM` base image lacks a child manifest for the requested platform. In `FROM --platform=$BUILDPLATFORM golang:1.25-alpine`, the **builder base** needs only the worker's platform, and `scratch` is empty. Yet Dockerfiles using `FROM vendor/image:tag` in the target stage require that image to support every target platform.

Fix: choose a multi-arch base image (pinning digests and scanning versions), or build native dependencies per architecture. Never fake platform metadata via `imagetools create` over mismatched layers/binaries.

### 16.4 QEMU Can Slow Builds, Crash, or Mask Bugs

Emulation works well in a pinch, yet can:

- Severely slow compilers/package managers in target stages.
- Hit unsupported syscalls or CPU instructions.
- Cause CI timeouts.
- Misrepresent CPU flags and real-world throughput.
- Hide races or alignment bugs surfacing only on real ARM64 hardware.

Our Go lab builds natively on `BUILDPLATFORM` so **cross-compilation needs zero QEMU**. If testing the ARM64 image on AMD64 under QEMU, mark it `emulated` and still schedule native testing.

### 16.5 `no such file or directory` Even Though Binary Exists

With dynamically linked Linux executables, the kernel reports "not found" when the **ELF interpreter/dynamic linker** declared by the binary is missing inside the container, even though `/app` exists.

Here `CGO_ENABLED=0` avoids libc dependencies for standard-library Go apps; apps needing CGO, OpenSSL, or native modules must package required runtime shared libraries.

Never blindly copy binaries into `scratch` assuming they run. Debug binary dependencies during build stage or with an authorized debug image in the lab (`scratch` has no shell).

### 16.6 BuildKit Cache or Platform Mix-Ups

With:

```dockerfile
ARG TARGETARCH
RUN echo "$TARGETARCH"
```

each target platform carries its own build args and cache keys, yet cache hits alone do not prove the right binary ran. Optimized builds legitimately share unchanged content layers across builds.

When suspecting cache mix-ups:

- Inspect Dockerfile `ARG` scoping.
- Read build logs and target platforms.
- Inspect image config `Architecture`.
- Compare against a scoped `--no-cache` rebuild in the lab.
- Never run `docker builder prune -a` on shared CI runners just to wipe cache.

## 17. CI/CD: Automating Dual-Architecture Builds and Publishes

### 17.1 Sound Pipeline Model

```mermaid
flowchart TD
    SRC["Reviewed source commit"] --> TEST["Unit/lint/secret checks"]
    TEST --> BUILD["Buildx two-platform build"]
    BUILD --> INDEX["Push OCI image index"]
    INDEX --> VERIFY["Inspect index: amd64 + arm64"]
    VERIFY --> A["Native AMD64 runtime smoke"]
    VERIFY --> B["Native ARM64 runtime smoke"]
    A --> GATE{"All required checks PASS?"}
    B --> GATE
    GATE -->|"Yes"| PROMOTE["Record/pin release digest"]
    GATE -->|"No"| BLOCK["Release blocked / investigate"]
    PROMOTE --> DEPLOY["Deploy digest to approved environment"]
    DEPLOY --> MON["Runtime monitoring + rollback readiness"]
```

A multi-arch CI build job **does not need** to run every platform's runtime tests inside one job. Split build/push and per-architecture smoke tests across matching runners — ensuring every downstream job pulls **the exact immutable index digest**, never a drifting tag.

### 17.2 Reference GitHub Actions Workflow

Example `.github/workflows/multiarch.yml` for an owned repository (lowercase repo name matching GHCR conventions):

```yaml
name: dualarch-image

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

jobs:
  build-and-publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout exact commit
        uses: actions/checkout@v4

      # QEMU supports emulation when needed; our Go Dockerfile builds natively.
      - name: Prepare QEMU when required
        uses: docker/setup-qemu-action@v3

      - name: Prepare Buildx
        uses: docker/setup-buildx-action@v3

      - name: Login to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push both platforms
        id: publish
        uses: docker/build-push-action@v6
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ghcr.io/${{ github.repository }}:sha-${{ github.sha }}
          build-args: |
            APP_VERSION=${{ github.sha }}
          provenance: true

      - name: Inspect multi-platform image index
        run: |
          docker buildx imagetools inspect \
            "ghcr.io/${{ github.repository }}:sha-${{ github.sha }}"
```

**Educational template only, not a complete release pipeline:** this workflow runs no native ARM64 smoke test, and `inspect` only prints output rather than failing if a platform is missing. Production needs explicit assertions and approval gates before deploy.

### 17.3 CI Hardening Checklist

- Push strictly from **protected/trusted refs**; untrusted pull requests must never receive registry write credentials.
- Pin GitHub Actions to **verified commit SHAs** under supply-chain policies, not mutable major tags.
- Pin base image/toolchain digests and enforce provenance; version tags are mutable.
- Scope `GITHUB_TOKEN`/OIDC strictly to required package permissions.
- Keep secrets out of `ARG`/`ENV` and prevent dumping raw env into logs.
- Isolate caches between untrusted PRs and trusted release branches so PRs cannot poison release caches.
- Verify the registry image index post-push and record the **index digest**.
- Run native ARM64 jobs on real ARM64 runners for native sign-off.
- Scan SBOMs/vulnerabilities per policy across **all child manifests** and base dependencies.
- Verify signatures and provenance prior to deploy where admission controls require it.
- Promote and roll back using immutable digests, never mutable tags.

### 17.4 Native ARM64 CI Testing Needs a Real Runner

Workflows can target ARM64 runner labels (e.g., an organization-managed **self-hosted ARM64 runner** or hosted ARM64 runner). Never copy tutorial runner labels blindly; verify the runner:

- Actually runs Linux/ARM64 hardware or managed ARM64 instances.
- Runs an authorized Docker Engine/runtime with an isolated image store.
- Can reach the registry to pull the exact index digest.
- Never exposes production Docker sockets to untrusted PR code.
- Executes the exact same smoke suite as the AMD64 runner.
- Reports platform and digest alongside logs/results.

Without a native ARM64 runner, CI can only assert **Build + index verification** while marking **ARM64 runtime NOT_RUN** prior to release.

### 17.5 Never Mistake Multi-Platform Builds for Multi-Platform Tests

Many templates merely configure:

```yaml
platforms: linux/amd64,linux/arm64
push: true
```

and report green. That is a **build pipeline** — it never executes the ARM64 binary natively. When runtime behavior or performance matters, add downstream native test jobs. Emulation catches obvious issues early yet rarely suffices as final release sign-off.

## 18. Image Security, Provenance, and SBOM per Platform

### 18.1 Multi-Arch Multiplies Artifacts to Govern

An index holding two manifests encompasses:

- Two distinct image configs.
- Separate binary layers.
- Potentially distinct base images and OS libraries per architecture.
- Different CVEs across AMD64 and ARM64.
- Manifest-level vs index-level provenance/SBOM attestations depending on exporter.
- Platform-specific runtime behavior or performance gaps.

Scanning only `linux/amd64` never proves the entire release clean. Confirm your scanner **resolves the index and scans every child platform**.

### 18.2 Tie Build Provenance to Source and Builder

A sound release record tracks:

- Git commit / source digest.
- Dockerfile and `go.mod`/lockfiles.
- Toolchain/base image digests.
- Buildx/BuildKit versions and builder identity.
- Target platforms.
- Non-secret build args.
- Timestamp and CI job ID per policy.
- Registry index digest and child manifest digests.
- SBOMs, vulnerability scans, and signatures/attestations.
- Native runtime test results paired with host architectures.
- Approved deployment environment.

If AMD64 and ARM64 under one tag were built from different commits, treat that as a **release integrity failure** even if both binaries run.

### 18.3 SBOMs Do Not Replace Runtime Tests

An SBOM inventories software components as tools detect them; it never proves:

- The binary targets the right instruction set.
- Image platform metadata matches binary contents.
- The app binds the expected port.
- TLS/DB interactions succeed.
- Zero runtime crashes occur on real ARM64 CPUs.
- Secrets stayed out of logs and caches.
- Rollouts/recoveries meet RTO.

SBOM/provenance establish **supply-chain integrity**; runtime tests prove **operational readiness**. Both complement each other.

### 18.4 Don't Grant Builders Full Host Access Just to Build

BuildKit/Buildx supports varied topologies: mounting the host Docker socket grants high daemon privilege; rootful DinD normally demands privileged containers; remote/rootless builders shift trust boundaries differently.

When architecting CI:

- Isolate trusted release builds from untrusted PR runs.
- Never mount production Docker sockets into build runners.
- Scope registry credentials strictly per repository.
- Never expose unauthenticated/unencrypted Docker daemon TCP sockets.
- Prefer ephemeral VMs/native builders for untrusted code.
- Monitor disk/cache consumption and clean up strictly by owner.
- Never run `docker system prune -a --volumes` on shared daemons.

Multi-arch builds never justify bypassing these security boundaries.

## 19. Caching, Reproducibility, and Optimizing Multi-Arch Builds

### 19.1 Partial Cache Sharing Across Builds

In our Dockerfile:

- `COPY go.mod` and `COPY main.go` hash identical source inputs.
- The build stage executes on `BUILDPLATFORM`, keying compiler runs on `TARGETARCH`.
- Emitted AMD64 and ARM64 binaries differ.
- Final image configs and platform metadata differ.
- Identical non-arch steps can still reuse cached layers cleanly.

**Neither expect completely separate caches from line 1 nor identical compiled layers across architectures.**

### 19.2 Why Multi-Stage Dockerfiles Shrink Images

Using `golang:1.25-alpine` as the runtime stage bundles compilers, toolchains, and sources unnecessary at runtime. Switching to `FROM scratch` leaves only the Go binary, which:

- Shrinks pulled image sizes noticeably.
- Removes shells, package managers, and build toolchains from runtime attack surface.
- Reduces OS package patching noise.
- Increases reliance on external observability since no debugging shell sits inside.

Always measure actual sizes rather than guessing fixed MBs; small images still require patching, scans, secret hygiene, and runtime hardening.

### 19.3 Minimizing Cache Invalidation

- Copy `go.mod` (and `go.sum` when present) before source files to keep dependency caches intact.
- Keep temporary/generated files out via `.dockerignore`.
- Pin toolchain and base image digests.
- Avoid dynamic timestamp/random build args on every build unless genuinely needed.
- For larger Go projects, consider BuildKit cache mounts for Go module/build caches scoped cleanly per trust boundary.
- Use ACL-scoped registry caches on ephemeral CI runners.
- Measure build timings per architecture rather than extrapolating from one cold run.
- Document clearly whether build workers run natively or emulated.

### 19.4 Registry Caching Carries Security Considerations

BuildKit supports exporting/importing caches via registries:

```bash
# Template requiring a real registry, dedicated permissions, and supporting exporter.
docker buildx build \
  --builder dualarch-builder-013 \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.invalid/team/dualarch-lab-013:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/dualarch-lab-013:buildcache,mode=max \
  --tag "$IMAGE_REF" \
  --push \
  .
```

Never run with placeholders. `mode=max` exports intermediate stage layers — so any secret leaked into intermediate layers ends up inside remote caches. Separate cache refs for trusted releases vs untrusted PRs with proper ACLs and retention so PRs cannot poison release caches.

### 19.5 Build Context, Platform, and Reproducibility

Reproducible builds require controlling:

- Source commit.
- Toolchain version/digest.
- Base image digest.
- Dockerfile frontend and BuildKit version.
- Dependency versions.
- Build arguments.
- Target platform.
- Timestamps/metadata when aiming for bit-for-bit reproducibility.
- Compression/exporter settings affecting manifest/layer hashes.
- Provenance/attestation settings.

`-trimpath` removes local path leaks from Go binaries yet **does not guarantee identical digests across every build**. Measure reproducibility empirically at the artifact layer.

## 20. Deploying Multi-Platform Images to Compose, Swarm, or Kubernetes

### 20.1 Standalone Compose on One Engine

Example configuration once a real index resides in the registry:

```yaml
name: dualarch-app-lab-013

services:
  app:
    # Substitute the real image index digest.
    image: registry.example.invalid/team/dualarch-lab-013@sha256:<actual-index-digest>
    ports:
      - "127.0.0.1:18093:8080"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      # scratch has no shell/curl; use an appropriate external or binary probe.
      # Never put test ["CMD", "curl", ...] on this scratch image.
      disable: true
```

**Reference YAML only — never run with placeholder digests.** Pulling an index in Docker Compose selects the child manifest matching the Engine's platform. Setting `platform: linux/amd64` on an ARM64 host overrides that and forces AMD64, requiring emulation or failing.

Since `scratch` lacks shells and `curl`, rely on external HTTP probes or package a dedicated health subcommand/distroless runtime.

### 20.2 Swarm With Mixed CPU Architecture Nodes

In mixed AMD64/ARM64 Swarm clusters, an **image index** lets each node pull its compatible child manifest **where supported by the Engine/runtime**. Operators must still:

- Confirm the index covers required platforms.
- Confirm every node can reach the registry.
- Never expect Swarm to build missing architectures.
- Configure placement/resource constraints appropriately.
- Ensure identical app behavior across both architectures.
- Keep rollback digests and working healthchecks.
- Monitor task failures per node/CPU architecture.
- Never rely on mutable tags as proof of rollout state.

If a workload requires CPU features present only on specific nodes, use explicit node labels/constraints rather than assuming `linux/arm64` alone suffices.

### 20.3 Mixed-Architecture Kubernetes Clusters

Kubernetes node runtimes similarly resolve child manifests from multi-arch image indexes, yet schedulers and runtimes **do not replace compatibility testing**.

Check:

- `kubernetes.io/arch` node labels and explicit nodeSelectors/affinities where needed.
- Registry index coverage for target nodes.
- Binary and shared library integrity per architecture.
- Node taints/tolerations, capacity, and availability zones.
- Admission policies and signature checks.
- Readiness/liveness probes.
- Ensuring stateful volumes/sessions are not pinned to incompatible CPU-specific paths.
- Per-architecture canary rollouts.
- Logs/metrics segmented by node architecture.

Avoid hard-coding `nodeSelector: kubernetes.io/arch: amd64` if workloads are meant to run across ARM64 nodes too — any selector should reflect an explicit, reviewed placement policy.

### 20.4 Index Digest vs Child Manifest Digest Deployments

**Index digest:** release-wide identifier allowing heterogeneous runtimes to pick matching child platforms.

**Child manifest digest:** locks strictly to one architecture; appropriate when intentionally pinning a single platform, yet breaks mixed-architecture fleets if deployed cluster-wide.

During rollout audits, record the release-level index digest alongside each node's resolved child digest/local image ID. **Never treat expected differences between index and child digests as tampering.**

## 21. Troubleshooting: Consolidated Symptom Reference

| Symptom | Likely cause | First evidence | Remediation |
| --- | --- | --- | --- |
| `docker buildx: command not found` | Missing Buildx plugin or wrong CLI | `docker buildx version` | Install/enable supported Docker Buildx on lab |
| `Cannot connect to Docker daemon` | Wrong context, daemon down, or socket permissions | `docker context show`, `docker version` | Select right Engine; never open port 2375 blindly |
| Builder fails to start | Image pull, permissions, disk, or BuildKit error | `docker buildx inspect --bootstrap` | Check host storage, network, and registry |
| Builder omits `arm64` | No emulator, no native worker, or setup issue | `buildx inspect`, Dockerfile | Use proper cross-compilation or native ARM64 builder |
| `RUN go build` fails: undefined `TARGETARCH` | Missing stage `ARG` declaration | Dockerfile build stage | Redeclare `ARG TARGETARCH`, verify context |
| Both images report `amd64` | Hard-coded `GOARCH` or stage platform bug | `image inspect`, Dockerfile `ARG` | Pass `TARGETARCH` to compiler; rebuild |
| ARM64 image hits `exec format error` | AMD64 binary inside, missing emulator, or wrong metadata | Image config, runner arch | Verify binary arch, run on native ARM64 or emulator |
| `no matching manifest for linux/arm64` | Registry index lacks ARM64 | `imagetools inspect` | Push both platforms together under one repo/tag |
| Go compile fails on CGO | Cross-linking native C libs | Build logs, `CGO_ENABLED` | Set `CGO_ENABLED=0` in lab; use cross/native toolchain in prod |
| Runtime `/app` not found despite `COPY` | Missing ELF dynamic interpreter | Binary/toolchain deps | Compile static binary or add runtime libs |
| `scratch` lacks `sh` | Minimal image by design | Dockerfile final stage | Debug externally or use a separate debug image |
| HTTP `curl` connection refused | App not listening, port mapping, or wrong host | Logs, inspect ports | Confirm `:8080` bind and running state |
| Host `curl` fails on remote context | Port published on remote daemon loopback | Docker context, daemon IP | Test from remote host/authorized route |
| `/info` returns `arm64` on AMD64 host | QEMU emulation active | Host `uname`, runner metadata | Mark **EMULATED**, schedule native ARM64 run |
| AMD64/ARM64 `/info` versions mismatch | Diverged build args or source commits | Release record and `/info` | Rebuild both from exact commit/version |
| `docker image inspect` missing image | Missing `--load` on `docker-container` builder | Build logs, builder driver | Pass `--load` (single-platform) or `--push` |
| Dual-platform `--load` fails | Classic store rejects multi-arch index | Engine image store / driver | Use `--push` or containerd store where supported |
| Push denied | Wrong registry auth or repo scope | Registry login, endpoint | Use least-privilege token scoped to repo |
| Registry tag shows only `amd64` post-build | Another job overwrote tag or pushed wrong ref | `imagetools inspect`, registry audit | Pin index digest, enforce immutable tags |
| `unknown/unknown` platform in registry | Provenance attestation descriptor | `--raw` media types/annotations | Separate attestations from runnable manifests |
| `FROM` base lacks ARM64 | Upstream base missing variant | Registry inspect base ref | Pick multi-arch approved base or adapt strategy |
| Multi-arch build runs terribly slow | Emulated `RUN` steps, cold cache, network | Build timings per stage | Keep build stage native / cross-compile / cache |
| Disk full from builders | Buildx cache and local image store | `docker system df -v` / `buildx du` | Clean strictly owned caches; never prune shared daemons |
| CI green yet ARM64 runtime crashes | Pipeline checked only build/index | CI test matrix | Add native ARM64 smoke stage |
| Metadata matches yet binary is wrong | Binary packaged under wrong platform descriptor | Binary inspect / runtime test | Rebuild cleanly; never edit descriptors manually |
| Permission denied inside `scratch` | Non-root `USER` lacks writable dirs | Logs, mounts | Provision ownership, tmpfs, or volumes |
| Outbound HTTPS TLS fails | `scratch` has no CA bundle | Outbound TLS logs | Copy CA bundle or use distroless/runtime base |
| Huge build context | Missing `.dockerignore` | Build context transfer size | Exclude `.git`/secrets/temps via `.dockerignore` |
| App hangs on `SIGTERM` | Signal handler / open connections | Logs/stop timeline | Bound graceful shutdown deadline |
| Scanner checks only one platform | Scanner doesn't traverse multi-arch indexes | Scan config + raw index | Scan each child manifest per policy |
| Index digest changes across runs | Mutable inputs, timestamps, or attestation diffs | Source/release record | Pin digest and control attestation/build inputs |
| Kubernetes ARM64 Pods `Pending` | Node scheduling, taints, or capacity | Pod events, node labels | Adjust node placement/capacity rules |
| Swarm ARM64 task fails start | Missing platform variant or incompatibility | `service ps --no-trunc` | Verify index and target node architecture |
| QEMU helper demands `privileged` | Kernel `binfmt_misc` modification | Runner security policy | Use native runners or dedicated lab VMs |

### 21.1 Never "Fix" Symptoms With Broad Privileges

When an ARM64 image hits `exec format error`, adding `--privileged` will not rewrite CPU instruction sets. When a registry holds only AMD64, restarting containers never generates an ARM64 child manifest. When Buildx omits output, `docker system prune` won't conjure local images. **Fix the exact failing layer: compiler/binary, metadata, registry, runtime, or network.**

## 22. Multi-Architecture Release Verification Runbook

### 22.1 Pre-Build

```text
[ ] Confirmed authorized Docker context and builder
[ ] Reviewed source commit and Dockerfile
[ ] Controlled Go toolchain / base image versions and digests
[ ] Kept secrets out of build context and build args
[ ] Verified disk, CPU/RAM, and registry permissions
[ ] Scoped TARGETOS/TARGETARCH properly inside stage
[ ] Confirmed dual targets linux/amd64 + linux/arm64
[ ] Identified native test environments for both (or documented limits)
```

### 22.2 After Per-Platform Builds

```text
[ ] AMD64 build clean, metadata shows linux/amd64
[ ] ARM64 build clean, metadata shows linux/arm64
[ ] Binary GOARCH differs matching each platform
[ ] APP_VERSION matches single release across both
[ ] Did not substitute Buildx success for native runtime tests
[ ] Prevented unsafe shared read/write access on builder caches
```

### 22.3 After Registry Push

```text
[ ] Single reference resolves to an image index / manifest list
[ ] Child linux/amd64 and linux/arm64 digests verified
[ ] Attestation descriptors classified separately
[ ] Real index digest logged in release record
[ ] No accidental tag overwrites by sibling jobs
[ ] Registry retention preserves rollback manifests/layers
[ ] CI metadata ties digests back to source commit/toolchain
```

### 22.4 Pre-Deploy

```text
[ ] AMD64 native smoke test PASS (or release blocked)
[ ] ARM64 native smoke test PASS (or release blocked)
[ ] Any emulated checks explicitly labeled EMULATED
[ ] Runtime needs no root/shell and handles signals cleanly
[ ] Platform-specific CVE/SBOM gates passed per policy
[ ] Deployment targets explicit index digest (or intentional child digest)
[ ] Target nodes can pull from registry
[ ] Rollout/rollback readiness and capacity reviewed
```

### 22.5 Post-Deploy

```text
[ ] Service running cleanly across both target node types
[ ] Per-node report records host arch and resolved image digest
[ ] HTTP/transaction behavior satisfies SLIs
[ ] Zero exec format error or image pull failures
[ ] Readiness and graceful shutdown behave within deadlines
[ ] Container logs/metrics leak no secrets
[ ] Rollback index digest remains pullable
```

**Definition of done:** the released image index holds valid AMD64/ARM64 child manifests, policy checks pass, and **runtime evidence exists per architecture**. Without a native ARM64 run, report **build/publish succeeded**, never **native runtime verified**.

## 23. Scoped Lab Cleanup

### 23.1 Verify Ownership Before Deleting Anything

On the lab Docker context:

```bash
docker context show
docker buildx ls
docker ps -a
docker image ls dualarch-lab-013
```

Remove solely resources **created by this lab that you own**. If `dualarch-builder-013` is shared with active jobs, leave it intact.

### 23.2 Stop/Remove the Lab Runtime Container

```bash
# Run only if this exact lab container still exists.
docker stop dualarch-app-lab-013
docker rm dualarch-app-lab-013
```

Foreground `--rm` containers clean themselves up on exit. Never delete unrelated containers merely sharing ports.

### 23.3 Remove Local Lab Image Tags

```bash
# Run only when no containers reference these images.
docker image rm dualarch-lab-013:amd64
docker image rm dualarch-lab-013:arm64
```

Deleting local tags does not alter remote registry releases. If other tags share the image ID, never force removal without verifying ownership.

### 23.4 Remove the Dedicated Builder

```bash
# Only if created by you with this exact name and idle.
docker buildx rm dualarch-builder-013
```

Removing a builder wipes its BuildKit state/cache depending on driver/flags, so **never run this on a shared builder**. Reset your CLI's active builder if it remains pointing at the removed name.

### 23.5 Remote Registry Cleanup Requires Separate Governance

**Never casually delete registry tags or indexes** once referenced by CI or deployments. Registry deletion rules must weigh:

- Active releases and rollback windows.
- Linked attestations, signatures, and SBOMs.
- Shared child manifests or layers referenced elsewhere.
- Retention rules and artifact immutability policies.
- Operator permissions and audit logging.

This lab does not require deleting registry artifacts automatically. **Never finish with `docker system prune -a --volumes`** on a daemon holding unrelated work.

## 24. Self-Check Questions

1. **What are the two target architectures here?** `linux/amd64` and `linux/arm64`.
2. **Which Docker architecture matches `x86_64`?** `amd64`.
3. **Which Docker architecture matches `aarch64`?** `arm64`.
4. **Is `linux/arm/v7` identical to `linux/arm64`?** No — they are distinct architectures/variants.
5. **What components form a Docker image platform?** OS/architecture, plus an optional variant.
6. **What does a multi-platform image tag normally point to?** An OCI image index or Docker manifest list.
7. **What lives inside an image index?** Descriptors to child manifests, platform metadata, and optional attestations.
8. **How does a child manifest differ from an image config digest?** A manifest points to config and layers; a config digest hashes the config JSON object itself.
9. **Why is a mutable tag unsafe for rollbacks?** Tags can be reassigned; digests identify immutable manifest/index content.
10. **What does `BUILDPLATFORM` mean?** The platform of the build worker executing that build stage.
11. **What does `TARGETPLATFORM` mean?** The platform the build is outputting artifacts for.
12. **Where does `TARGETARCH` come from?** BuildKit's global automatic platform arguments, which must be redeclared with `ARG` inside stages.
13. **Why is `FROM --platform=$BUILDPLATFORM` helpful?** Lets the compiler run natively on the builder while cross-compiling.
14. **Which variables tell Go to emit an ARM64 binary?** `GOOS=linux GOARCH=arm64` with a supporting toolchain.
15. **What role does `CGO_ENABLED=0` play in this lab?** Produces a static Go binary free of native C library dependencies.
16. **Why omit `--platform=$BUILDPLATFORM` on the final `scratch` stage?** The final image must inherit the target platform's metadata.
17. **What is the goal of a multi-stage Dockerfile?** Separate build toolchains and source files from minimal runtime images.
18. **Does `scratch` contain `sh`?** No.
19. **How can `scratch` run this Go app?** The binary is statically cross-compiled for Linux and needs no libc.
20. **Can you run `docker exec sh` inside a `scratch` container?** No, there is no shell binary.
21. **Does `EXPOSE 8080` open a host port?** No — it is metadata only.
22. **Does `docker buildx build --platform linux/arm64` prove native ARM64 execution?** No.
23. **How does emulation differ from cross-compilation?** Emulation executes a foreign binary on another CPU; cross-compilation runs the compiler natively on the build host to emit target machine code.
24. **Why doesn't building this lab require QEMU?** The Go compiler runs natively on `BUILDPLATFORM` and cross-compiles for `TARGETARCH`.
25. **When is QEMU needed?** When executing ARM64 binaries on AMD64 hosts, or running target-arch `RUN` steps without a native worker.
26. **How do `--load` and `--push` differ?** `--load` imports into a local Engine store; `--push` uploads images/indexes to a registry.
27. **Why avoid assuming `--load` works for two platforms on classic stores?** Classic Docker image stores generally cannot hold a multi-platform index locally.
28. **Which command inspects a registry index?** `docker buildx imagetools inspect <ref>`.
29. **Why doesn't `docker image inspect` prove registry multi-arch support?** It inspects only a local daemon image.
30. **What does `imagetools inspect --raw` reveal?** Raw JSON of indexes, manifests, and platform descriptors.
31. **What can platform `unknown/unknown` represent?** Provenance/SBOM attestation descriptors, not runnable images.
32. **Why isn't seeing two child manifests in an index proof the app works?** Metadata doesn't execute binaries; runtime checks are still needed.
33. **Which fields does `/info` return in this lab?** `goos`, `goarch`, and `version`.
34. **Does `goarch=arm64` under AMD64 + QEMU count as native ARM64 PASS?** No — that is an emulated test.
35. **What does true native ARM64 verification require?** A real Linux ARM64 Engine/runner and runtime smoke evidence.
36. **Why include `/ready` and `/live` in smoke tests?** Verifies HTTP readiness beyond container process startup.
37. **Why can matching platform metadata still trigger `exec format error`?** Wrong binary compiled inside, or missing emulator on mismatched host CPUs.
38. **What causes `no matching manifest for linux/arm64`?** The registry reference lacks a manifest for that platform.
39. **What if an ARM64 base image doesn't exist?** Target stage builds fail; select a multi-arch base or adjust dependencies/strategy.
40. **What happens if a single-platform push overwrites a multi-arch tag?** That tag loses its multi-arch index.
41. **Why pin base image digests?** Prevents silent toolchain or dependency drift.
42. **What does `.dockerignore` protect?** Reduces context bloat, cache churn, and accidental secret uploads.
43. **Should tokens be passed via build `ARG`?** No; use BuildKit secret mounts cleanly per policy.
44. **Can multi-arch images have different vulnerabilities per architecture?** Yes, due to distinct compiled binaries, base layers, and libraries.
45. **Does an SBOM replace native runtime testing?** No.
46. **What resources does a `docker-container` Buildx builder hold?** A BuildKit container and cache on the active Engine.
47. **Why avoid deleting a shared builder?** Wipes caches and disrupts others' active builds.
48. **Why does an index digest differ from a local image ID?** Indexes and image configs are distinct OCI object types.
49. **What does `docker pull --platform` do?** Instructs the daemon to select the specific platform variant from an index/reference.
50. **Where does `127.0.0.1` bind on a remote Engine?** The remote daemon host's loopback, not your laptop.
51. **Why can't Compose/Kubernetes/Swarm fix wrong-architecture images?** Orchestrators only schedule/pull matching metadata; binaries inside must still fit.
52. **Without a native ARM64 runner, what should a report state?** Build/publish can report PASS, while ARM64 native runtime remains NOT_RUN.
53. **Does an OCI index guarantee both architectures came from one commit?** No; provenance and CI release gates must enforce that.
54. **When would you deploy a child manifest digest over an index digest?** When intentionally locking to a single specific platform under policy.
55. **Why isn't local AMD64 testing enough for mixed-CPU fleets?** Misses ARM64 execution, native libs, and platform-specific runtime defects.
56. **What advantages do static Go binaries plus `scratch` bring here?** Minimal runtime dependencies and small attack surface for lab focus.
57. **Is a tiny image automatically secure?** No; patching, scanning, secrets hygiene, and runtime hardening still matter.
58. **How do you stop cache poisoning between PRs and releases?** Isolate cache refs/permissions across trust boundaries and verify outputs.
59. **Why record index digests in release records?** Ensures deploys and rollbacks pull the exact approved multi-platform set.
60. **What is the core closing takeaway?** **Build both target platforms accurately, verify the registry image index, and smoke-test the app on each runtime architecture; never let one "Buildx SUCCESS" line stand in for all three.**

**Key takeaway:** **A multi-platform image is not a single binary magically running on every CPU.** BuildKit/Buildx produces `linux/amd64` and `linux/arm64` image variants; an OCI image index or Docker manifest list binds them under one release reference. Use `BUILDPLATFORM` for native toolchains, `TARGETOS/TARGETARCH` for cross-compilation, `docker image inspect` for local metadata, `docker buildx imagetools inspect` for registry indexes, and **run smoke tests on hosts/runners matching each CPU architecture**. QEMU emulation provides useful early yet bounded evidence — never label it native testing. Keep sources, toolchains, digests, and provenance aligned, keep secrets out of builds, release by index digest, and cleanly separate **BUILD PASS**, **REGISTRY PASS**, and **RUNTIME PASS** before shipping to production.
