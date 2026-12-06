# Releasing Multi-Architecture Images from Appropriate Runners

A development team has `arm64` laptops, `amd64` deployment servers, and a pool of cost-saving `arm64` workers. Same Dockerfile, same `registry.example.com/team/api:1.2.3` tag—yet deployment fails with `no matching manifest for linux/arm64` or `exec format error`. Even harder to spot: the registry displays both platforms, yet only the `amd64` variant was actually tested; the `arm64` variant has a broken binary, native library, or startup command.

In the **CI/CD Integration** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson focuses on **releasing a multi-architecture Docker/OCI image from appropriate runners/builders**, rather than merely appending `--platform linux/amd64,linux/arm64` and calling it done. We will choose among native runners, QEMU emulation, and cross-compilation; design Dockerfiles/BuildKit stages; structure Buildx pipelines; publish to registries via immutable digests; merge manifest indexes when building distributedly; and verify each platform before deployment.

**Principle:** a multi-platform image is **one shared reference** pointing to **distinct image variants**. Every variant must be built for the right OS/CPU/ABI, tested in a suitable environment, and backed by release evidence; a green build on an `amd64` runner does not automatically prove code works on `arm64`.

## Learning Objectives

After this lesson, you can:

1. Distinguish the architectures of the **runner**, **BuildKit builder node**, **Dockerfile build stage**, and **target image platform**.
2. Explain the structure **OCI image index/manifest list → platform-specific manifests → config/layers**.
3. Choose the right build strategy among QEMU, native runners/build nodes, or cross-compilation based on workload and testing needs.
4. Use `docker buildx ls`, `docker buildx inspect --bootstrap`, `docker version`, and `uname -m` to determine real build capabilities.
5. Write Dockerfiles using `BUILDPLATFORM`, `TARGETOS`, and `TARGETARCH` to produce target-matching executables, avoiding `exec format error` and missing dynamic loaders.
6. Build/push a unified index for `linux/amd64` and `linux/arm64` with one builder when appropriate.
7. Design pipelines where **each platform runs on its corresponding runner**, pushing each manifest by digest and assembling the index with `docker buildx imagetools create` without racing on the same tag.
8. Inspect the registry index, pull/run each variant, and verify the app responds with the right architecture.
9. Keep releases secure using immutable digests, least-privilege registry credentials, secret mounts, SBOM/provenance, caching, and promote/rollback policies.
10. Diagnose errors involving runner arch mismatches, binfmt/QEMU, missing manifests, tag races, Buildx image stores, registry access, and build cache.

## 1. What a Multi-Platform Image Is—and Is Not

### 1.1. One Tag, Multiple Manifests

When `docker pull` or `docker run` fetches a multi-platform reference, the container runtime selects a variant based on target platform (OS, architecture, and variant). The registry does not ship a "universal multi-arch binary" to every host; it serves an **image index** allowing selection of the **platform-matching manifest**.

~~~mermaid
flowchart TB
    T["registry.example.com/team/api:1.2.3"] --> I["OCI image index / Docker manifest list"]
    I --> A["linux/amd64 manifest\nx86-64 config + layers"]
    I --> B["linux/arm64 manifest\nAArch64 config + layers"]
    I -.-> C["attestation/SBOM manifests\nif present"]
    N1["x86-64 Linux host"] -->|"pull platform amd64"| A
    N2["ARM64 Linux host"] -->|"pull platform arm64"| B
~~~

The index has its **own digest**; each platform manifest has its **own digest**; the image config (usually the local image ID) also has its own digest. Never treat these three digests as interchangeable.

Example structure:

~~~text
tag: team/api:1.2.3
  index digest: sha256:<index-digest>
  ├─ linux/amd64  -> manifest sha256:<amd64-digest>
  └─ linux/arm64  -> manifest sha256:<arm64-digest>
~~~

Values inside `<...>` are **descriptive placeholders**, not valid hashes. The index may also list attestation manifests (appearing as `unknown/unknown` in some outputs), which does not mean the image lacks a platform.

### 1.2. CPU Architecture Is Part of the Platform, Not the Tag Name

| Value | Meaning | Notes |
| --- | --- | --- |
| `linux/amd64` | Linux x86-64 | `amd64` in OCI does not require an AMD-brand CPU |
| `linux/arm64` | Linux AArch64 | Apple Silicon Macs have arm64 CPUs, yet Docker Linux containers run inside a Linux VM |
| `linux/arm/v7` | Linux ARM 32-bit v7 variant | Needs ARM 32-bit binaries/runtime; never infer from arm64 |
| `windows/amd64` | Windows container on amd64 | Depends on Windows container base/host compatibility |
| `linux/386` | Linux x86 32-bit | Add only when genuinely targeted and tested |

Never confuse `linux/arm64` with macOS `darwin/arm64`. A Docker Engine running Linux containers runs **Linux images** even when invoked from macOS or Windows.

### 1.3. Why Never Publish Twice to the Same Tag?

If job A builds `linux/amd64` and pushes `api:1.2.3`, while job B builds `linux/arm64` and pushes the **exact same tag** `api:1.2.3`, the last push can overwrite the tag with a **single-platform manifest** for whichever finished last. Both jobs report "success", yet the registry tag no longer points to a two-platform index.

**Correct:** each job publishes its artifact **without competing for one final tag** (by digest or distinct tags), waits for all jobs to succeed, and then **a single merge job** creates and publishes the final index. Alternatively, use one Buildx builder supporting both platforms to publish the index in a **single build invocation**.

### 1.4. Index Presence Does Not Prove the Application Runs

A builder can emit an image manifest labeled `arm64` while copying an x86-64 executable inside; running it on an arm64 host fails with `exec format error`. Or a valid `linux/arm64` binary may require a shared library or ELF loader absent from the runtime image.

Hence multi-platform releases need **three verification layers**:

1. **Metadata:** index contains all OS/arch variants required by contract.
2. **Artifact:** binaries/layers match each runtime with valid packages/platform.
3. **Execution:** live runtime tests on each platform (preferably native) pass health and behavior checks.

## 2. Distinguish Runner, Builder, Build Stage, and Runtime Target

### 2.1. Four Environments Can Have Four Different Architectures

~~~mermaid
flowchart LR
    R["CI runner\npipeline host"] --> B["Buildx builder\nBuildKit daemon + worker nodes"]
    B --> S["Dockerfile stage\nBUILDPLATFORM"]
    S --> O["Image variant\nTARGETPLATFORM"]
    O --> D["Deployment host\nruntime platform"]
~~~

A GitHub Actions job on `ubuntu-latest` (typically `amd64` for x86 runners) can connect to a remote BuildKit builder backed by an `arm64` node. Conversely, an `amd64` builder can produce an **arm64 target** via QEMU or a cross-compiler with zero native arm64 workers.

**Therefore, `runs-on` alone is not proof of the final executable's architecture.** Verify the builder, target args, final image config, and runtime tests.

### 2.2. Inventorying Runner Platforms

On a Linux runner/host:

~~~bash
uname -m
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Common mappings:

~~~text
uname -m: x86_64  -> image platform linux/amd64
uname -m: aarch64 -> image platform linux/arm64
~~~

`uname -m` reports the architecture of the **OS executing the command**, which can differ from a selected remote builder. `docker info` reflects the connected Docker daemon, not necessarily the CLI host. `docker buildx inspect --bootstrap` shows nodes and platforms the builder claims to support; **"supported" does not mean native**—it may rely on QEMU.

On Docker Desktop, the runtime host is a Linux VM on macOS/Windows. In CI, runners may be VMs or self-hosted machines; confirm how runner labels map to OS/architecture **inside that exact environment**.

### 2.3. Start from the Deployment Matrix, Not from `--platform`

Example product contract:

| Environment | OS/CPU | Requirement | Release Evidence |
| --- | --- | --- | --- |
| Production API | `linux/amd64` | Mandatory | Native smoke/integration tests |
| ARM worker pool | `linux/arm64` | Mandatory | Native smoke/job processing tests |
| 32-bit edge | `linux/arm/v7` | Unsupported | Do not publish this variant |
| Windows container | `windows/amd64` | Out of scope | Do not publish Windows manifest |

A **release contract** should state at minimum: OS/architecture/variant, kernel/ABI/libc constraints, base image support, required test suites, target runtime (Docker Engine/Swarm/Kubernetes), image tag/digest, and owner.

Never append `linux/arm/v7` just because Buildx lists it. Every published platform entails responsibility for security patches, base image updates, and runtime testing for that variant.

### 2.4. What Makes a Runner "Appropriate"?

An "appropriate" runner is more than a matching CPU architecture. It must also:

- Run pipeline-supported Docker/Buildx/BuildKit versions.
- Hold authorized access to **build contexts, dependencies, registries**, CAs, and network endpoints.
- Have sufficient CPU/RAM/disk/inodes to build, test, and cache.
- Run toolchains/builders independently or within safe boundaries for untrusted PR code.
- Withhold registry push tokens from unvalidated jobs.
- Have the right architecture/OS to execute **tests that cannot be emulated**.
- Have verified labels/versions/capabilities—not just a name like `arm64-runner`.

**An x86 runner with QEMU can build arm64**, yet that is no proof it qualifies for **native ARM testing** when the product requires hardware-level verification.

## 3. Choosing a Build Strategy: QEMU, Native Nodes, or Cross-Compilation

| Strategy | Where Builds Execute | Pros | Limitations |
| --- | --- | --- | --- |
| **QEMU/binfmt emulation** | One runner emulates target arch instructions | Easy to start; needs no second physical host | Slow compiling/compressing; syscalls/ABI/behavior still need testing |
| **Multiple native BuildKit nodes** | Builder spans real amd64 and arm64 workers | High performance; suits heavy workloads | Must operate builder nodes, connectivity, and caches |
| **CI matrix with native runners** | amd64 job on amd64 runner; arm64 job on arm64 runner | Native test execution, distributed load | Requires manifest merging, artifact handoff, registry rights |
| **Cross-compilation** | Compiler on build arch emits target arch binary | Fast for Go/Rust and supporting toolchains | CGO/native deps/target ABI complexity; tests don't run on target |
| **Managed multi-node builder** | Build service supplies native nodes | Less builder-farm maintenance | Cost, quotas, data locality, trust boundaries |

### 3.1. QEMU: Use Where Suitable, Never Mistake for Native

Docker Desktop generally includes emulation inside its Linux VM. Some current BuildKit distributions ship built-in QEMU user-mode support; otherwise `binfmt_misc`/QEMU host registration managed by administrators may be needed.

**Never run `docker run --privileged ... --install all` reflexively on shared runners or production hosts.** `binfmt` registration affects the host kernel and other builds; prefer pre-prepared runner images or managed build environments with least privilege.

Heavy C/C++ builds, compression, or native extensions under emulation can slow down dramatically. Benchmark with real measurements rather than guessing ARM is slower than x86 from CPU names alone.

### 3.2. Native Buildx Nodes: One Builder, Multiple Machines

Suppose you have **two authorized Docker contexts**:

~~~text
node-amd64  -> Docker Engine/BuildKit on Linux x86-64
node-arm64  -> Docker Engine/BuildKit on Linux AArch64
~~~

Create a multi-node builder:

~~~bash
docker buildx create --name ci-multi --driver docker-container --use node-amd64
docker buildx create --name ci-multi --append node-arm64
docker buildx inspect --builder ci-multi --bootstrap
~~~

Use this only when both contexts exist and you are authorized to create builders on both hosts. For remote Docker, use secured SSH/TLS connections; **never expose unencrypted Docker daemon TCP port 2375**. On shared builders, follow CI platform policy for selecting, upgrading, or removing nodes.

Then:

~~~bash
docker buildx build \
  --builder ci-multi \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

BuildKit dispatches work to matching worker nodes; a single `--push` publishes the multi-platform index upon success. **Testing each variant remains mandatory**; native compilation does not guarantee entrypoints, cert chains, or integration logic work.

### 3.3. Cross-Compile: Compile for Target, Test on Target

Go supports cross-compilation via `GOOS`/`GOARCH`. In a Dockerfile, `FROM --platform=$BUILDPLATFORM` keeps the toolchain on the builder's architecture while `ARG TARGETOS`/`ARG TARGETARCH` direct the compiler to emit binaries for the target architecture.

Watch out for `CGO_ENABLED=1` or languages with native modules: they often require C cross-compilers, target sysroots, shared libraries, ABI matching, and libc compatibility. Pure-Go `CGO_ENABLED=0` binaries are simpler, though never assume every Go app avoids native libraries.

**Testing cross-compiled builds is crucial:** if `RUN go test ./...` executes inside a `--platform=$BUILDPLATFORM` stage, tests run on the **build arch**, not the target arch. Before claiming "arm64 tested", run the executable/test suite on a native arm64 runner (or explicitly document emulation limits).

### 3.4. When to Combine Strategies

- **Small apps, few native deps:** one runner + QEMU and `buildx --push` can suffice for dev/labs.
- **Go/Rust apps with reliable cross-compilers:** cross-compile rapidly, then run variant tests on native runners.
- **Heavy C/C++/Python native extensions:** prefer native x86 + ARM builders/runners to avoid slow emulation and subtle bugs.
- **Large-scale CI:** native runner matrix pushing per-platform manifests by digest, merging the index once.
- **No native ARM CI available:** use QEMU for provisional smoke checks while explicitly recording the limitation/risk; never advertise as native-tested.

## 4. Buildx, Builder Drivers, and Image Export Paths

### 4.1. A Builder Is Not the Docker Image Store

`docker buildx` drives BuildKit via drivers:

- `docker` driver: BuildKit embedded in Docker Engine; multi-platform support depends on the Engine's image store/config.
- `docker-container` driver: BuildKit runs inside its own container supporting flexible multi-platform builds; outputs **do not automatically load into the Engine image store**.
- `remote`/`kubernetes`/managed cloud drivers: the builder may live entirely outside the CI runner.

Newer Docker Engine/Docker Desktop setups with the **containerd image store** support local manifest lists; the **classic image store** does not support loading multi-platform indexes the same way. Hence output flags and exporters matter more than whether a tag appeared earlier.

### 4.2. Distinguishing `--push`, `--load`, and `--output`

| Export Option | Primary Result | Best For |
| --- | --- | --- |
| `--push` | Publishes image/manifest(s) to registry | **Multi-architecture releases** |
| `--load` | Imports result into local Docker image store | Testing **one platform** on Engine, or multiple if store supports |
| `--output type=oci,dest=...` | OCI layout tar artifact | Controlled artifact archival/transfer |
| `--output type=local,dest=...` | Exports files from final stage | Exporting binaries, not a registry image release |
| No explicit output when builder doesn't auto-load | Result stays only in build cache | Easily confused with "image published" |

With a `docker-container` builder and classic image store, passing `--load` for `linux/amd64,linux/arm64` typically errors out on unsupported multi-platform local load. **Never ignore that error and claim a multi-platform image exists**; use `--push` and inspect the registry index, or configure the containerd image store for local multi-arch testing.

### 4.3. Two Questions About One Build Command

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

If this succeeds, it builds/pushes **two platform manifests and one index**. Still ask:

1. **Where** did each stage execute? Native node, QEMU, or cross-compiler?
2. **What was tested** on each final variant? Did it execute on a target native node?

Two platform names in a flag never prove the application actually runs or performs acceptably on both architectures.

## 5. Small Go Source Lab: Know Exactly Which Variant Is Running

This lab uses an HTTP server written with only the **Go standard library**—no database, cloud account, or third-party packages. `/platform` returns `runtime.GOOS/runtime.GOARCH` **of the actual running binary**, while `/healthz` serves smoke checks.

Because the focus is **CI runners/Buildx**, Go keeps cross-compilation easy to observe. Python/Node/Java or C/C++ still follow the same image index structure, though native extensions, wheels/JNI, libc, and package managers require their own checks.

### 5.1. Practice Directory Layout

~~~text
multiarch-release-lab/
├── go.mod
├── main.go
├── Dockerfile
└── .dockerignore
~~~

Learners create this directory **on their own practice machine**, not inside the current content module. Run Docker commands only on authorized Engines/runners; `registry.example.com` below is a **placeholder** to replace with a registry you own.

### 5.2. `go.mod`

~~~go
module example.com/multiarch-release-lab

go 1.27
~~~

Go `1.27` is a real illustrative 2026 release; in production, select the latest supported patch release and pin base images by digest/release policy. This module has **no external dependencies**, so no `go.sum` is needed in the lab.

### 5.3. `main.go` — Print Live Platform and Shut Down Gracefully

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os/signal"
    "runtime"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("/platform", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        _, _ = fmt.Fprintf(w, "%s/%s\n", runtime.GOOS, runtime.GOARCH)
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    ctx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer stop()
    go func() {
        <-ctx.Done()
        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 5*time.Second,
        )
        defer cancel()
        if err := server.Shutdown(shutdownCtx); err != nil {
            log.Printf("graceful shutdown failed: %v", err)
        }
    }()

    log.Printf("starting on %s/%s", runtime.GOOS, runtime.GOARCH)
    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
~~~

This unauthenticated HTTP code is solely for the lab, **not a public production API template**. It lacks TLS, tracing, rate limits, and business logic; bind to host loopback during tests so the demo endpoint stays off the Internet.

### 5.4. `Dockerfile` — Compile for Target While Builder Stage Runs on Build Platform

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build

WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server .

FROM scratch
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

**Key technical points:**

- `FROM --platform=$BUILDPLATFORM` runs the compiler natively on the build node, avoiding unnecessary emulation of the compiler toolchain.
- `ARG TARGETOS` and `ARG TARGETARCH` bring **BuildKit-populated variables** into stage scope for `RUN`.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH` instructs the Go compiler to emit the target binary rather than defaulting to the runner's architecture.
- `CGO_ENABLED=0` produces a Go binary free of target C toolchain/runtime dependencies in this lab.
- Final `FROM scratch` has no shell, `curl`, CA bundle, or libc. Suitable for this HTTP-only lab; real apps needing TLS clients/CA trust, timezones/certs, or debugging/observability must account for them.
- `USER 10001:10001` avoids root, though it does not by itself prove full image security.

**Trap:** omitting `GOOS`/`GOARCH` and copying the binary from a `--platform=$BUILDPLATFORM` stage into a target-platform final image can publish an arm64 manifest holding an **amd64 binary**. Correct metadata will not fix the wrong binary.

### 5.5. `.dockerignore`

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
build/
dist/
reports/
~~~

Trimming the build context reduces risk of streaming unneeded credentials/artifacts to a remote builder. `.dockerignore` is only one control layer; never embed secrets via Dockerfile `ARG`/`ENV` or commit them to source.

### 5.6. Test One Platform on Its Matching Runner

On a **Linux amd64 runner** or lab Docker Engine capable of running `linux/amd64`:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  --tag multiarch-lab:amd64 .

docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:amd64
docker run -d --rm --name multiarch-lab-amd64 \
  --platform linux/amd64 \
  -p 127.0.0.1:18088:8080 multiarch-lab:amd64
curl --max-time 5 http://127.0.0.1:18088/healthz
curl --max-time 5 http://127.0.0.1:18088/platform
docker stop multiarch-lab-amd64
~~~

Expected output on amd64:

~~~text
/healthz  -> ok
/platform -> linux/amd64
~~~

On a **Linux arm64 runner**, similarly for target arm64 (using a free lab port):

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  --tag multiarch-lab:arm64 .

docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:arm64
docker run -d --rm --name multiarch-lab-arm64 \
  --platform linux/arm64 \
  -p 127.0.0.1:18089:8080 multiarch-lab:arm64
curl --max-time 5 http://127.0.0.1:18089/healthz
curl --max-time 5 http://127.0.0.1:18089/platform
docker stop multiarch-lab-arm64
~~~

Expect `/platform` to return `linux/arm64`. These examples **were not executed while authoring the lesson**; verify your live runner, Docker daemon, free ports, and build execution.

**Never run `docker stop` on someone else's lab container names:** pick distinct names on collisions. `--rm` removes only the stopped container, never unrelated images or volumes.

### 5.7. Prove Real Behavior Instead of Checking Only the Architecture Label

`/platform` confirms the Go binary reports the expected runtime arch, yet **does not prove full business logic works**. A multi-architecture release should execute:

1. Unit tests on each native runner.
2. Startup, signal handling, and smoke tests on the **final image**, not only builder stages.
3. Integration tests covering native libs, DNS, TLS, filesystem permissions, serialization, and CPU-specific paths.
4. Load/latency/memory tests per requirement across CPU classes.
5. Image/SBOM/CVE scans on **each platform manifest**.

If tests ran `go test` on an x86 builder without ever running the ARM image, release records must state **cross-compiled, ARM not yet runtime-tested**, never "ARM passed".

## 6. Release Approach A: Single Runner with Buildx and QEMU

A simple starting point for small projects or when native arm64 runners are unavailable. One Linux `amd64` CI job sets up QEMU if needed, configures a Buildx builder, and pushes both platform variants under one tag/index.

### 6.1. CLI Steps Once Registry Access Is Configured

Assuming the Section 5 lab Dockerfile, right Docker context, and your own registry:

~~~bash
docker buildx create \
  --name multiarch-publish-lab \
  --driver docker-container \
  --bootstrap \
  --use
docker buildx inspect --builder multiarch-publish-lab --bootstrap

docker buildx build \
  --builder multiarch-publish-lab \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/multiarch-lab:1.0.0 \
  --provenance=mode=min \
  --sbom=true \
  --push .
~~~

**Sample commands only:** `registry.example.com` is not a live configured registry. To run, substitute a registry you own, configure push permissions, and keep tokens out of shell history. Without working QEMU/cross-compilation, stages may fail or crawl.

This creates a uniquely named builder; if that builder already belongs to someone else, **do not delete it**. Pick another name or use an assigned CI builder.

### 6.2. Inspect the Registry Index, Not Just Build Logs

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/multiarch-lab:1.0.0
~~~

Confirm the output includes both:

~~~text
linux/amd64
linux/arm64
~~~

with corresponding platform descriptors. Each variant holds its manifest digest; the tag points to the image index. With attestations enabled, `inspect` may also show `unknown/unknown` manifests; never mistake those for broken runtime platforms and discard the release.

### 6.3. Why Might `docker images` Not Show the Result?

With the `docker-container` Buildx driver, `--push` sends artifacts directly to the registry **without loading multi-platform images into the local Docker Engine**. Therefore:

~~~bash
docker image ls
~~~

not showing the new tag does not prove build/push failed. Check the registry via `imagetools inspect` and pull the platform you need to test.

Conversely, `--load` with a classic image store works only for single-platform local testing. **Never switch to `--load` and drop `--push`** when the goal is releasing a multi-platform CI image to deployment nodes.

### 6.4. Sample GitHub Actions Workflow Publishing from One `amd64` Runner

Illustrative workflow file `.github/workflows/publish-one-runner.yml` (create **in your practice repository**, not inside this module):

~~~yaml
name: publish-multiarch-single-runner

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

concurrency:
  group: image-publish-${{ github.ref }}
  cancel-in-progress: false

env:
  # Replace with a GHCR path your repo/org is authorized to publish to.
  IMAGE: ghcr.io/example-org/multiarch-lab

jobs:
  publish:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout trusted source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up QEMU for non-native build steps
        uses: docker/setup-qemu-action@v4

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to GitHub Container Registry
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push multi-platform index
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
          provenance: mode=min
          sbom: true
          cache-from: type=gha,scope=multiarch-lab
          cache-to: type=gha,scope=multiarch-lab,mode=max

      - name: Verify both architectures exist in the registry index
        env:
          REF: ${{ env.IMAGE }}:${{ github.sha }}
        shell: bash
        run: |
          set -euo pipefail
          docker buildx imagetools inspect "$REF"
          docker buildx imagetools inspect --raw "$REF" |
            jq -e '
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
              and
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
            '

      - name: Record published image digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          test -n "$DIGEST"
          printf 'Published: %s@%s\n' "$IMAGE" "$DIGEST" >> "$GITHUB_STEP_SUMMARY"
~~~

**Requirements to run:** repo must contain the lab Dockerfile/Go files; `ghcr.io/example-org/multiarch-lab` replaced with a writable path; GHCR package permissions allow workflow writes; runner has Docker daemon/Buildx; registry and cache backend reachable. Major versions reflect documentation as of late 2026; **production should pin reviewed commit SHAs** and manage action runtime updates.

**Step breakdown:**

1. `on: push` on `main` and `workflow_dispatch` do not trigger on PRs; `if: github.ref == 'refs/heads/main'` also blocks manual dispatches from other branches from wielding publish rights. Branch protections and workflow permissions remain necessary.
2. GHCR uses `GITHUB_TOKEN` with `packages: write`; actual rights also depend on repo/package settings.
3. QEMU is registered before Buildx so the builder detects non-native execution support if needed.
4. Build-Push Action sends a single multi-platform build request and pushes the index.
5. `imagetools inspect --raw` + `jq` verifies **presence of both variants**; still not a native ARM runtime test.
6. The release digest is written to the job summary for promotion/deployment/auditing.

**Limitation:** this pipeline checks index metadata without running a **native arm64 runtime test**. It illustrates the QEMU strategy; for higher assurance, add per-architecture test jobs or adopt Approach B.

### 6.5. Why Not Publish `latest` from Every Workflow?

`latest`/`main` tags can be mutated by competing runs. If an older slow job finishes and pushes after a newer job, the tag reverts to an older artifact even though the source branch moved forward.

In the sample workflow, the tag uses `github.sha`, preventing **two different commits** from racing over one mutable release tag. If you still expose `latest` or `stable`, **promote post-validation** in a serialized job with approvals and source digest checks, never from per-platform build jobs.

## 7. Release Approach B: Native Runner Matrix and Merging the Image Index

When workloads compile slowly under QEMU or need native ARM runtime tests, run **each architecture on a native runner**. Each job produces **one platform manifest**, uploads its **manifest digest** as metadata to a merge job, and only after both succeed is the final tag published.

~~~mermaid
flowchart TD
    SRC["Single source commit + Dockerfile"] --> A["linux/amd64 runner\nnative build + smoke test"]
    SRC --> B["linux/arm64 runner\nnative build + smoke test"]
    A --> A1["Push amd64 manifest by digest"]
    B --> B1["Push arm64 manifest by digest"]
    A1 --> C["Merge job\nawaits both digests"]
    B1 --> C
    C --> D["imagetools create\nOCI image index"]
    D --> E["Registry tag created once"]
    E --> F["Inspect variants + image digest"]
    F --> G["Promote/deploy by index digest"]
~~~

### 7.1. Map Runners Using Real OS/Architecture

GitHub-hosted runners use labels such as (availability/quotas depend on plan/account):

| Required Platform | Illustrative Runner | Verify Inside Job |
| --- | --- | --- |
| `linux/amd64` | `ubuntu-24.04` | `uname -m` must be `x86_64` |
| `linux/arm64` | `ubuntu-24.04-arm` | `uname -m` must be `aarch64` |

For self-hosted runners, labels might be `[self-hosted, linux, X64]` and `[self-hosted, linux, ARM64]`, yet because **organizations configure labels manually**, always verify the actual host, Docker daemon, and builder. Never assume `ubuntu-latest` is ARM just because your code sets `GOARCH=arm64`.

If native ARM runners are unavailable, **fail clearly**, switch to QEMU with documented limitations, or use an approved managed native builder. **Never label an x86 host as `ARM64`** just to turn a matrix green.

### 7.2. Why Push by Digest?

Two concurrent jobs run:

~~~text
Job A publishes: ghcr.io/example-org/app@sha256:<amd64-manifest-digest>
Job B publishes: ghcr.io/example-org/app@sha256:<arm64-manifest-digest>
~~~

Both manifests now live in the **same registry/repository** without touching any shared `:release` tag. The merge job then references both by digest to assemble:

~~~text
ghcr.io/example-org/app:<commit-sha>  -> OCI index
    ├── linux/amd64 manifest
    └── linux/arm64 manifest
~~~

This avoids tag races and lets the merge job verify **every expected artifact exists**. Never build two separate tagged images and repeatedly `docker push` the same tag; the last push leaves a single-platform tag.

### 7.3. Rules for Passing Artifacts Between Jobs

GitHub Actions jobs **do not share Docker image stores or filesystems**. Therefore:

- Per-platform jobs must **push manifests to the registry** or upload appropriately formatted artifacts.
- The merge job receives **verified digests** via job artifacts/outputs.
- Never pass a local image tag name assuming the merge job's Docker daemon has that image.
- Digest artifacts must bind to the **exact workflow run/commit** from trusted build steps.
- If any digest is missing, **fail the release** rather than publishing a partial index missing arm64.

The next section shows a complete workflow implementing this pattern.

## 8. GitHub Actions Workflow: Two Native Runners → One Image Index

This example targets a repo holding the four lab files from Section 5. It launches two matrix jobs on **Linux x86-64 and Linux ARM64**, smoke-tests the locally loaded image on each native runner, and pushes each platform **without a final tag**. The `merge` job waits for both, reads the digest files, builds the index, and records the **index digest**.

**Configuration required before running:** replace `ghcr.io/example-org/multiarch-lab` with an owned/writable GHCR repo; configure `GITHUB_TOKEN`/`packages: write`; confirm `ubuntu-24.04-arm` runner access; use trusted code on `main`. This example **was not live-executed during lesson authoring**. If native ARM hosted runners are unavailable, use a hardened self-hosted ARM runner or managed native builder.

### 8.1. Complete Workflow to Study

Create `.github/workflows/publish-native-matrix.yml` inside your **practice repository**:

~~~yaml
name: publish-multiarch-native-matrix

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

concurrency:
  group: native-release-${{ github.ref }}
  cancel-in-progress: false

env:
  # Replace with a GHCR path your repository is authorized to push to.
  IMAGE: ghcr.io/example-org/multiarch-lab

jobs:
  build-platform:
    if: github.ref == 'refs/heads/main'
    strategy:
      fail-fast: true
      matrix:
        include:
          - arch: amd64
            platform: linux/amd64
            runner: ubuntu-24.04
            uname: x86_64
          - arch: arm64
            platform: linux/arm64
            runner: ubuntu-24.04-arm
            uname: aarch64

    runs-on: ${{ matrix.runner }}

    steps:
      - name: Checkout source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Verify runner CPU is native for the assigned platform
        env:
          EXPECTED_MACHINE: ${{ matrix.uname }}
        shell: bash
        run: |
          set -euo pipefail
          actual="$(uname -m)"
          echo "Runner machine=$actual"
          test "$actual" = "$EXPECTED_MACHINE"
          docker version

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Build and smoke-test final image on native runner
        env:
          TARGET: ${{ matrix.platform }}
          ARCH: ${{ matrix.arch }}
        shell: bash
        run: |
          set -euo pipefail
          docker buildx build \
            --platform "$TARGET" \
            --load \
            --tag "multiarch-smoke:$ARCH" .

          docker run -d --rm \
            --name "multiarch-smoke-$ARCH" \
            --platform "$TARGET" \
            -p 127.0.0.1:18088:8080 \
            "multiarch-smoke:$ARCH"

          trap 'docker rm -f "multiarch-smoke-$ARCH" >/dev/null 2>&1 || true' EXIT

          ready=0
          for i in $(seq 1 20); do
            if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
              ready=1
              break
            fi
            sleep 1
          done
          test "$ready" -eq 1

          observed="$(curl -fsS --max-time 5 http://127.0.0.1:18088/platform)"
          echo "Observed runtime platform: $observed"
          test "$observed" = "$TARGET"

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push one platform by digest
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: ${{ matrix.platform }}
          outputs: type=image,name=${{ env.IMAGE }},push-by-digest=true,name-canonical=true,push=true
          provenance: mode=min
          sbom: true
          cache-from: type=gha,scope=multiarch-${{ matrix.arch }}
          cache-to: type=gha,scope=multiarch-${{ matrix.arch }},mode=max

      - name: Export immutable manifest digest for merge job
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
          mkdir -p "$RUNNER_TEMP/digests"
          touch "$RUNNER_TEMP/digests/${DIGEST#sha256:}"

      - name: Upload digest artifact
        uses: actions/upload-artifact@v4
        with:
          name: digests-${{ matrix.arch }}
          path: ${{ runner.temp }}/digests/*
          if-no-files-found: error
          retention-days: 1

  merge:
    needs: [build-platform]
    runs-on: ubuntu-24.04
    outputs:
      index_digest: ${{ steps.assemble.outputs.index_digest }}

    steps:
      - name: Download platform digest files
        uses: actions/download-artifact@v4
        with:
          pattern: digests-*
          path: ${{ runner.temp }}/digests
          merge-multiple: true

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Merge native variants and publish one release tag
        id: assemble
        working-directory: ${{ runner.temp }}/digests
        shell: bash
        run: |
          set -euo pipefail
          shopt -s nullglob
          files=( * )
          test "${#files[@]}" -eq 2

          sources=()
          for file in "${files[@]}"; do
            [[ "$file" =~ ^[a-f0-9]{64}$ ]]
            sources+=("$IMAGE@sha256:$file")
          done

          docker buildx imagetools create \
            --metadata-file "$RUNNER_TEMP/index.json" \
            --tag "$IMAGE:$GITHUB_SHA" \
            "${sources[@]}"

          docker buildx imagetools inspect "$IMAGE:$GITHUB_SHA"
          docker buildx imagetools inspect --raw "$IMAGE:$GITHUB_SHA" |
            jq -e '
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
              and
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
            '

          index_digest="$(jq -r '."containerimage.descriptor".digest' "$RUNNER_TEMP/index.json")"
          [[ "$index_digest" =~ ^sha256:[a-f0-9]{64}$ ]]
          echo "index_digest=$index_digest" >> "$GITHUB_OUTPUT"
          printf 'Published index: %s@%s\n' "$IMAGE" "$index_digest" >> "$GITHUB_STEP_SUMMARY"

  verify-published:
    needs: [merge]
    strategy:
      fail-fast: true
      matrix:
        include:
          - arch: amd64
            runner: ubuntu-24.04
            platform: linux/amd64
          - arch: arm64
            runner: ubuntu-24.04-arm
            platform: linux/arm64
    runs-on: ${{ matrix.runner }}
    steps:
      - name: Login for pulling the published artifact
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Smoke-test exact published image index on native runner
        env:
          INDEX_DIGEST: ${{ needs.merge.outputs.index_digest }}
          TARGET: ${{ matrix.platform }}
          ARCH: ${{ matrix.arch }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$INDEX_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
          ref="$IMAGE@$INDEX_DIGEST"
          docker pull --platform "$TARGET" "$ref"
          docker run -d --rm \
            --name "published-test-$ARCH" \
            --platform "$TARGET" \
            -p 127.0.0.1:18088:8080 "$ref"
          trap 'docker rm -f "published-test-$ARCH" >/dev/null 2>&1 || true' EXIT

          ready=0
          for i in $(seq 1 20); do
            if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
              ready=1
              break
            fi
            sleep 1
          done
          test "$ready" -eq 1

          observed="$(curl -fsS --max-time 5 http://127.0.0.1:18088/platform)"
          test "$observed" = "$TARGET"
          echo "Verified released digest $INDEX_DIGEST on $TARGET"
~~~

### 8.2. Guardrails Inside the Workflow

| Guardrail | Risk If Omitted |
| --- | --- |
| `runs-on` tied to `matrix.runner` | An arm64 job could run on x86 and merely cross-compile |
| `uname -m` checked against `matrix.uname` | Mislabeled runner still reports "success" |
| `buildx --load` for **one** platform only | Local multi-platform load unsupported by classic stores |
| `docker run` + `/platform` on native runner | Only checks manifest metadata without executing binary |
| Registry login placed after smoke test | Avoids exposing push credentials during test-only steps |
| `push-by-digest=true` | Two jobs overwrite one tag and lose a variant |
| Digest format validation | Merging invalid filenames/metadata instead of manifest digests |
| `needs: [build-platform]` | Merging before both builds succeed |
| Asserting **exact 2 digest files** | Publishing an index missing one platform |
| `imagetools inspect --raw` | Index built yet arch descriptors malformed |
| `--metadata-file` | Failing to capture **final index digest** for promotion |
| `concurrency` | Concurrent branch runs clobbering tags/metadata |

### 8.3. Why Empty Digest Filenames of 64 Hex Characters?

In the per-platform job:

~~~bash
digest="sha256:0123...abc"  # Descriptive only; not a real digest
touch "$RUNNER_TEMP/digests/${DIGEST#sha256:}"
~~~

The filename uses only the **hash part**, stripping `:` which can cause path/artifact-name issues across platforms. The file is empty because **the filename itself carries the digest**; the merge job reconstructs `image@sha256:<hash>` from filenames.

In production, you can store JSON metadata containing `platform, digest, source commit, build ID` with signature/hash checks; filenames keep the demo workflow concise while tying both artifacts to the **same GitHub workflow run** via `needs`.

### 8.4. Why Does `merge` Not Rebuild the Image?

`docker buildx imagetools create` assembles an index/manifest list **from source manifests already in the registry**. It never re-runs `RUN go build`, copies no layers from the runner's local store, and needs no emulator.

Conditions:

1. Source manifests/digests were pushed successfully.
2. The merge job can **read** sources and **write** the index to the registry.
3. Source descriptors carry accurate platform metadata.
4. No competing job overwrites the final tag immediately afterward.

If a platform job fails, `needs` skips `merge`. **Never** add fallbacks like "if amd64 passes, publish amd64 alone under the multiarch tag" when the release contract requires both.

### 8.5. The Release Digest Is the Index Digest, Not the amd64 Digest

In the workflow, each matrix job's `steps.build.outputs.digest` is its **per-platform output digest**. After `imagetools create`, `index.json` holds the **final image index digest**. When deploying multi-platform in Swarm/Kubernetes:

~~~text
ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

lets runtimes pick the right node variant; **never** deploy the `amd64` variant digest as the sole reference across a heterogeneous cluster.

### 8.6. Consistency Across Both Runners

Two runners may differ on:

- Stale base image cache or different mirrors if base tags are mutable.
- BuildKit, Go compiler, OS libc, and build flag versions.
- Timezone, timestamps, locale, `SOURCE_DATE_EPOCH`.
- QEMU registration, binfmt, CPU feature flags.
- Upstream dependencies/registry artifacts changing between jobs.

Hence both must build from the **same source SHA and dependency policy**. Pin base image digests/indexes, use lockfiles, record toolchains/provenance, and verify reproducible builds per arch if needed. **Never force amd64 and arm64 digests to match**—distinct architectures naturally produce different binaries, layers, and digests.

### 8.7. If Native ARM Runners Are Not Yet Available

Three responsible options:

1. Use entitled hosted ARM runners per GitHub runner docs or hardened self-hosted ARM runners.
2. Use multi-node native Buildx builders/managed builders while still runtime-testing on real ARM hardware.
3. Use QEMU for initial builds/tests, **explicitly mark missing native ARM QA**, and block production if the contract requires native testing.

**Never fake an ARM variant by editing the manifest descriptor of an amd64 image.** An OCI index labeled `arm64` will not make x86 binaries run on ARM.

## 9. Verifying the Release: Inspect the Registry Index and Run Each Variant

### 9.1. Inspect the Index with `imagetools`

Once pushed, from a host with registry read access:

~~~bash
docker buildx imagetools inspect \
  ghcr.io/example-org/multiarch-lab:<commit-sha>
~~~

Replace `<commit-sha>` and image path with live values. Check at minimum:

- Top-level digest and media type of the image/index.
- Presence of `linux/amd64` and `linux/arm64` descriptors.
- Valid digest on each descriptor, pointing to no unrelated release.
- No unexpected extra platforms (`linux/arm/v7`, `windows/amd64`) outside contract.
- Extra manifests for SBOM/provenance/attestations; **never misread `unknown/unknown` as a broken runtime CPU**.

### 9.2. Automated Checks Against Raw OCI JSON

Against a valid registry image index:

~~~bash
docker buildx imagetools inspect \
  --raw ghcr.io/example-org/multiarch-lab:<commit-sha> |
  jq -e '
    any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
    and
    any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
  '
~~~

`jq -e` exits non-zero if the expression evaluates to `false`/`null`, preventing CI from passing an index missing a target. On a **single-platform manifest** lacking `.manifests`, this check fails (appropriate when the contract requires multi-platform).

**What is still missing?** Both descriptors can exist while layers/binaries are broken or one arch went untested. Inspection is **metadata verification**, not runtime verification.

### 9.3. Pull by Index Digest on Each Native Host

With the **real index digest** from the merge job:

~~~bash
docker pull \
  --platform linux/amd64 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

on a Linux amd64 host, and:

~~~bash
docker pull \
  --platform linux/arm64 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

on a Linux arm64 host. `<index-digest>` values are placeholders; use actual output from `--metadata-file` or the registry.

On each host, bind a free lab loopback port and run:

~~~bash
docker run -d --rm --name release-smoke \
  -p 127.0.0.1:18088:8080 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>

curl -fsS --max-time 5 http://127.0.0.1:18088/healthz
curl -fsS --max-time 5 http://127.0.0.1:18088/platform
docker stop release-smoke
~~~

Run **only in authorized environments**, substituting the real digest and free ports/names. Expect `linux/amd64` and `linux/arm64` respectively. If `curl` runs before the server binds, add a bounded retry loop as shown in Section 8.

### 9.4. Why Must Tests Use the Digest **After Merging**?

Testing `myapp:arm64-test` and then deploying `myapp:latest` leaves a gap where tags can shift. Even from the same commit, rebuilding with slightly different build args/time/cache can yield non-identical binaries.

**Test the exact released artifact:** the image index digest is the stable release identity; testing `repository@sha256:<index>` ensures runtimes select variants from the exact published index. Record this in release records.

### 9.5. Manifest Checks vs. Behavioral Tests

| Layer | Test | Catches |
| --- | --- | --- |
| Builder capability | `buildx inspect --bootstrap` | Builder missing target support |
| Build | `buildx build --platform` | Compiler/layer instruction failures |
| Registry | `imagetools inspect --raw` | Missing arch/broken index |
| Static binary | `file`, `readelf` where available | Wrong ELF machine/loader/ABI |
| Native runtime smoke | `docker run` on matching runner | `exec format error`, startup/port failures |
| Per-arch integration | DB/queue/TLS/file/CPU features | Functional bugs, native deps |
| Deployment canary | Staging per node type | Scheduling, registry auth, volumes/networks |
| Production monitoring | Error budgets/latency/alerts | Traffic regressions |

**Never call a build "release green"** while tests for any supported target remain pending or lack a native runner.

## 10. Digest-Based Releases, Promotion, and Rollback

### 10.1. Distinguish Candidate Tags from Stable Tags

A robust pipeline has at least two phases:

~~~mermaid
flowchart LR
    A["Commit SHA"] --> B["Build amd64 + arm64"]
    B --> C["Candidate OCI index\n:commit-sha"]
    C --> D["Index + native runtime + integration tests"]
    D --> E{"All targets passed?"}
    E -->|No| F["Block promotion + open issue"]
    E -->|Yes| G["Approval / release policy"]
    G --> H["Promote index digest\n:1.2.3 / :stable"]
    H --> I["Deploy by digest"]
    I --> J["Monitor + rollback policy"]
~~~

Section 8 creates `:<commit-sha>` **before** post-merge verification to provide a testable reference. That tag remains a **candidate artifact** until `verify-published` and all tests/approvals finish; never auto-deploy it to production merely because `merge` passed.

### 10.2. Promote Without Rebuilding Variants

Once index digest `sha256:...` passes tests, operators can attach a version tag pointing to the **exact same image index** with `imagetools create` per registry/release workflow:

~~~bash
# Illustrative syntax: substitute valid source digest and owned registry tag.
docker buildx imagetools create \
  --tag ghcr.io/example-org/multiarch-lab:1.2.3 \
  ghcr.io/example-org/multiarch-lab@sha256:<validated-index-digest>
~~~

Per CLI docs, when the source is already an index, this copies the index to the target tag without recompiling. Still verify registry/index annotations/provenance policies; creating new tags still requires **write** permissions. Always inspect the promoted tag and verify the expected digest.

**Note:** if using a mutable `stable` tag, allow only one authorized pipeline with locks/concurrency groups/approvals to update it. Where registries support immutable tags, keep version tags non-overwritable to protect rollbacks.

### 10.3. Deployment Targeting the Index Digest

In a heterogeneous Linux cluster:

~~~yaml
services:
  api:
    image: ghcr.io/example-org/multiarch-lab@sha256:<validated-index-digest>
    deploy:
      replicas: 3
~~~

This illustrates only the image reference; supply real digests, networks, storage, secrets, and policies. In Docker Swarm, each worker resolves its platform variant from the index; if a node runs an OS/arch absent from the index, its task fails.

Deploying by **index digest** guarantees all nodes pull the exact recorded release snapshot—preventing drift during scaling or restarts unlike mutable tags.

### 10.4. Rollbacks Require Retaining Both Old Variants

If a new release crashes on ARM while x86 stays healthy:

- Roll back the **entire index release** to preserve consistency.
- Or run per-node-pool canary rollouts per design, if the system tolerates mixed versions transiently.
- Never patch only the ARM manifest of a live release with an un-QA'd image.

Rolling back to a prior index digest works only if the registry still retains the index **and all child manifests/layers**, nodes can pull them, and secrets/configs/data schemas remain compatible.

### 10.5. Never Substitute Local Image ID for Index Digest

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_REF
docker image inspect --format '{{json .RepoDigests}}' IMAGE_REF
~~~

`.Id` is typically the local variant's config digest, **different from** the OCI index digest. Putting `docker image inspect .Id` into an index deployment manifest breaks registry resolution.

**The source of truth for a multi-arch release is the registry index digest**, linked to commit/build attestations and test results.

### 10.6. Dropping Support for a Platform

Never drop `linux/arm64` from a release just because ARM runners are offline today. If the product contract supports ARM production, that is a **release blocker**. Deprecating a platform requires an explicit plan: inventory deployed nodes, notify stakeholders, migrate workloads, announce end-of-support, and define rollback criteria.

Conversely, do not keep publishing an EOL `linux/arm/v7` variant merely out of habit; retire it through owned policy, telemetry review, and risk assessment.

## 11. Supply-Chain Security in Multi-Platform Pipelines

### 11.1. Building for Two Architectures Does Not Make a Release Trustworthy

A multi-platform index can be compromised by:

- Pull request Dockerfiles/source injecting commands into the builder.
- Base image tags shifting between two matrix jobs.
- Compromised package registries, Go module proxies, npm/pip registries, or caches.
- Overly broad registry credentials leaked via logs/build args.
- Unisolated self-hosted runners shared across different trust levels.
- One architecture skipping vulnerability scans or building with altered source/flags.
- Final tags overwritten outside approved release workflows.

**Control** source provenance, build identities, artifact digests, package inventories, and push rights at every stage rather than merely checking an index has two manifests.

### 11.2. Never Pass Secrets via `ARG`/`ENV` in Dockerfiles

**Avoid**:

~~~dockerfile
ARG REGISTRY_TOKEN
RUN curl -H "Authorization: Bearer $REGISTRY_TOKEN" https://example.com/private-dep
~~~

Build args, command traces, and history can expose secrets in metadata/logs/caches. If a build step truly needs a credential, use **BuildKit secret mounts**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS fetch
RUN --mount=type=secret,id=dep_token \
    test -s /run/secrets/dep_token && \
    echo "token is present; do not print its contents"
~~~

This **snippet illustrates mounting/checking a secret** with no real download logic. BuildKit mounts the token temporarily inside that exact `RUN`, never adding it to `ENV` or copying it into the final image.

In CI:

~~~bash
# Run only with credentials from a secret store on a trusted runner.
docker buildx build \
  --secret id=dep_token,env=DEP_TOKEN \
  --platform linux/amd64 \
  --push --tag registry.example.com/team/api:1.2.3 .
~~~

Supply real token sources and tags in managed environments. **Never echo tokens** or run untrusted steps with `DEP_TOKEN`. Apply consistent dependency/secret access policies across all image variants.

### 11.3. Separate PR Validation from Credentialed Release Jobs

| Job | Source Trust | Appropriate Registry Rights | Behavior |
| --- | --- | --- | --- |
| Fork pull request | Potentially untrusted | **No push secrets** | Lint/test/build without publishing protected tags |
| Push to reviewed main branch | Policy-trusted commit | May push to candidate repo | Build/push by digest |
| Merge/promote | Uses digests strictly from passing workflow | Protected tag/index write rights | Assemble index/retag once |
| Production deploy | Verified artifact + approval | **Pull-only** read access; separate deploy identity | Pull by digest, roll out |

**Strictly avoid** `pull_request_target` workflows checking out/running untrusted PR code with elevated registry/secret access. On self-hosted runners, untrusted code can also target the runner filesystem or Docker socket; enforce isolation, ephemeral runners, and internal network egress blocks.

### 11.4. Protect Docker Daemons and QEMU/binfmt Hosts

Docker sockets/daemons hold immense host power—often near-equivalent to host admin. Never mount `/var/run/docker.sock` into workloads merely for CI convenience. For remote BuildKit/Engines, use SSH/TLS certificate auth rather than unauthenticated public TCP endpoints.

QEMU/binfmt registration modifies host kernel config; prefer pre-configured approved runner images. Never run privileged helpers from arbitrary PRs or on shared production nodes.

### 11.5. Per-Artifact SBOM and Provenance

Buildx/BuildKit can attach **SBOM** and **provenance** attestations:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=min \
  --sbom=true \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

Option availability and attestation storage depend on BuildKit/registry exporter/version. **An SBOM inventory does not replace CVE scanning**; provenance records build metadata per attestation mechanics yet **does not by itself prove the builder wasn't compromised**.

In matrix pipelines, verify SBOM/provenance **for every platform artifact** bound to the final index digest; never scan `linux/amd64` and claim `linux/arm64` is verified. Attestations can introduce non-runtime descriptors into the index, so automated checks should filter by `platform.os` and `platform.architecture`.

### 11.6. Artifact Signing and Deployment Policy

Organizations can sign the image index digest using tools like Sigstore Cosign, enforce signature/provenance verification via admission policies, and allow deployments strictly from approved registries/repositories.

**Distinguish clearly:**

- **Digest**: content identity.
- **Signature**: proof an identity/key signed that digest per trust scheme.
- **SBOM**: component inventory.
- **Vulnerability scan**: matching inventory against advisories.
- **Provenance**: source/builder/invocation claims.
- **Native runtime tests**: behavioral proof on target hosts.

None replaces the others. Signing an ABI-broken image will not make it run on ARM.

### 11.7. Keep Accountability Clear When Rebuilding One Platform Only

If only arm64 failed, rebuild/push its per-platform manifest and assemble a **new index with a new digest**, even though the amd64 variant did not change. Never overwrite old index digests; immutable digests keep rollbacks/reconciliation accurate. Re-test/re-attest the **new index** and tie it to the source SHA and release ticket.

Never reuse a version tag declared immutable once index contents change. Create a new candidate build/release and promote properly.

## 12. Caching, Performance, and Runner Cost

### 12.1. Build Cache Is Not a Published Image Output

BuildKit caches layers/steps to skip work on future builds, yet **cache is not a published OCI index**. Even a cache-hit pipeline must export via `--push` and verify the registry output.

Factors affecting cache:

- Dockerfile layer ordering and early lockfile `COPY`s.
- Base image digests and toolchain versions.
- Build args (including `TARGETARCH` and `TARGETOS` here).
- Builder and target architectures.
- External cache backend/namespace, TTL, and permissions.
- Package manager cache mounts and network availability.

### 12.2. Scope Caches by Architecture to Prevent Overwrites

With GitHub Actions `type=gha`:

~~~yaml
cache-from: type=gha,scope=multiarch-amd64
cache-to: type=gha,scope=multiarch-amd64,mode=max
~~~

and for the ARM job:

~~~yaml
cache-from: type=gha,scope=multiarch-arm64
cache-to: type=gha,scope=multiarch-arm64,mode=max
~~~

If both jobs write to the **same scope**, one platform can displace the other's cache metadata, yielding erratic hit rates. Splitting scopes also prevents races/evictions, at the cost of less sharing of platform-independent layers.

Docker's GitHub Actions cache backend relies on **GitHub Cache service API v2**; outdated self-hosted runners/Buildx/BuildKit can hit legacy API shutdown errors. On cache exporter errors, inspect builder/cache API versions and permissions rather than **ignoring real build errors assuming every non-zero exit is a cache miss**.

### 12.3. Cache Write Rights Differ from Registry Push Rights

A token with `packages: write` for GHCR **does not automatically** permit writing GitHub Actions cache on every event. Cache writes follow separate branch/PR/fork policies.

When cache export is strictly an optimization:

~~~yaml
cache-from: type=gha,scope=multiarch-amd64
cache-to: type=gha,scope=multiarch-amd64,mode=max,ignore-error=true
~~~

`ignore-error=true` keeps cache export failures from breaking builds; **it does not fix permissions** or ensure cache persistence. Emit logs/metrics distinguishing "image pushed yet cache not saved" from "build/push failed".

### 12.4. Registry Cache as an Alternative

Outside GitHub Actions or when sharing cache across self-hosted builders:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --cache-from type=registry,ref=registry.example.com/team/api:cache-amd64 \
  --cache-to type=registry,ref=registry.example.com/team/api:cache-amd64,mode=max \
  --tag registry.example.com/team/api:test-amd64 \
  --push .
~~~

A cache ref is a **dedicated registry artifact** needing retention/security policies, push/pull rights, and storage budgets. Never deploy cache tags at runtime or let untrusted jobs write caches consumed by protected builds.

### 12.5. `RUN --mount=type=cache` Does Not Automatically Enter GitHub Actions Cache

In a Dockerfile:

~~~dockerfile
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
~~~

cache mounts persist Go module downloads across builds on a builder; per Docker docs, `type=gha` cache export **does not automatically bundle cache mount contents the way layer cache works**. Carrying cache mounts across ephemeral runners requires a separate workflow mechanism evaluated for security and integrity; never assume `--cache-to type=gha` saves every cache path.

### 12.6. Measure QEMU vs. Native Performance

| Build Style | Main Cost Drivers | Optimization |
| --- | --- | --- |
| QEMU | Compiler/native builds/arch-specific `RUN` under emulation | Cross-compile or use native ARM runners |
| Native matrix | Startup of two runners, artifact handoff, duplicated context | Per-arch caches, parallel tests |
| Multi-node builder | Node operations, network transfers | Shared caches/affinity and monitoring |
| Cross-compile | C toolchains/sysroots/native deps | Pin toolchains and test target ABI |
| Remote/managed builder | Network latency, quotas, streaming source | Shrink build context, scope caches/credentials |

Never promise "native is always cheaper" if ARM/cloud runners cost more on tiny workloads; compare **p50/p95 build times, cache hits, CPU-minutes, registry egress, and environment failures** using your pipeline's own data.

### 12.7. Speedups Must Never Erode Reliability

Running `go test`/lint on amd64 is fast, yet if the release contract demands arm64 runtime testing, **never cut the arm64 job for speed**. Parallelize test stages, optimize caches, and use native runners—never skip mandatory checks or mislabel an x86 binary as arm64.

## 13. Troubleshooting Multi-Arch Build, Push, Merge, and Runtime

### 13.1. Layered Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Multiarch release failed"] --> B{"Which stage failed?"}
    B -->|Runner scheduler| C["runs-on / labels / CPU availability / quotas"]
    B -->|BuildKit build| D["Builder driver/platforms/QEMU/toolchain"]
    B -->|Push| E["Registry auth/TLS/permissions/cache exporter"]
    B -->|Merge| F["Digest files/manifest sources/tag race"]
    B -->|Pull/deploy| G["Index missing target/registry access"]
    B -->|Runtime| H["Wrong binary/ELF loader/native libs/app behavior"]
    C --> I["Check uname -m / buildx inspect"]
    D --> I
    E --> J["Image ref + manifest digest + logs"]
    F --> J
    G --> J
    H --> K["Test exact image digest on native target"]
    I --> L["Fix exact layer, build/push new artifact"]
    J --> L
    K --> L
    L --> M["Verify both amd64 and arm64 before promote"]
~~~

### 13.2. Symptom → Cause → Primary Check Table

| Symptom | Possible Cause | Priority Check / Fix |
| --- | --- | --- |
| `ubuntu-24.04-arm` job never scheduled | Runner unavailable, quota/plan/policy | Check GitHub runner labels/entitlements; use provisioned native ARM |
| Runner labeled arm64 yet `uname -m=x86_64` | Mislabeled self-hosted runner | Fail fast, fix runner inventory |
| `buildx inspect` omits arm64 | Builder lacks worker/QEMU/cross support | Inspect driver/nodes/platforms, configure appropriately |
| `exec format error` inside `RUN` | Builder tries running target binary lacking binfmt/native node | Cross-compile properly or assign native/QEMU builder |
| ARM build very slow | Build stages running under QEMU | Measure timings; switch to native nodes/host build stage |
| `multiple platforms feature is currently not supported for docker driver` | Builder/image store/driver lacks export support | Use `docker-container` driver and `--push` |
| Multi-arch `--load` fails | Classic image store or single-manifest exporter | Test single platforms via `--load` or use containerd store |
| `no matching manifest for linux/arm64` | Registry index lacks arm64 descriptor | `imagetools inspect --raw`, rebuild/publish arm64 |
| Index lists arm64 yet `exec format error` at startup | arm64 variant holds amd64 binary or wrong ABI | Inspect binary, fix `TARGETARCH`, test natively |
| `no such file or directory` even though binary exists | Missing ELF loader or script interpreter | Check libc/shebang/loader inside final image |
| `pull access denied` on runner or deploy node | Missing registry rights/token | Configure login/least-privilege pull rights |
| `x509: certificate signed by unknown authority` | Runner/node lacks registry CA trust | Fix CA/trust on the exact Docker daemon/BuildKit |
| `manifest unknown` after merge | Source digests GC'd, wrong repo, not pushed | Check source artifact digests and registry |
| `imagetools create` fails | Missing source manifests or write permissions | Verify source registry/repo, auth, media types |
| Only one arch remains after two push jobs | Both platform jobs pushed the same mutable tag | Push by digest, then merge once |
| Merge finds only one digest artifact | One job failed/canceled or upload/download mismatched | Block merge; assert exactly 2 digests |
| `jq` returns false | Raw JSON lacks expected `manifests[]` or platform | Inspect index/media types and CI policy |
| `unknown/unknown` in index | Likely SBOM/provenance attestation manifests | Filter runtime descriptors by OS/arch |
| Cache API v1 shutdown error | Outdated self-hosted Buildx/BuildKit | Upgrade toolchain / gha backend v2 |
| `cache-to type=gha` permission denied | Cache policy/event forbids writes | Fix policy/skip cache export without masking build errors |
| Registry `:latest` points to older version | Concurrent publish jobs on mutable tag | Use commit candidate tags, serialize promotion |
| x86 release passes while ARM crashes | Only x86/cross-compile tested; no native test | Run native ARM smoke/integration on index digest |
| Manifest digest taken from `docker image inspect .Id` | Local variant's config digest | Capture **index digest** from imagetools/merge metadata |
| Swarm tasks run only on x86 nodes | Missing ARM image or x86-only placement | Check node arch, scheduler constraints, image index |
| Docker Desktop behaves differently from Linux CI | Mac/Windows host VM, different builder/runtime | Record actual OS/runtime/platform from Engine |

Error messages in this table represent **common patterns**, not a universal error-code spec across all Docker/BuildKit/registry versions. Read exact logs and state at the **failing stage** before changing anything.

### 13.3. Run Four Read-Only Checks First

~~~bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
docker buildx imagetools inspect IMAGE_REF
~~~

Replace `IMAGE_REF` with a real registry tag/digest. On a CI failure, capture:

~~~text
Source SHA:
Job ID / runner label:
Runner uname -m:
Buildx builder / driver / nodes:
Target platform:
Dockerfile TARGETOS/TARGETARCH:
Registry image ref:
Output manifest digest:
Final index digest:
Failure stage:
Sanitized error:
~~~

**Never paste auth tokens, private keys, or full environment dumps into tickets.** Distinguish the runner's `uname -m` from a remote BuildKit worker's architecture so you fix the right host.

### 13.4. Valid Image Index That Still Crashes on ARM

Procedure:

1. Verify the top-level index includes `linux/arm64`.
2. Pull using the real index digest on a **native arm64 host**.
3. Inspect `.Os`/`.Architecture` of the pulled image, run the container, and capture exit code/logs.
4. On `exec format error`, inspect the compiled binary's ELF Machine, Dockerfile `TARGETARCH`, `COPY --from`, and platform overrides.
5. On `no such file`, inspect dynamic loader, interpreter/shebang, and libc compatibility.
6. If the service starts yet behaves wrongly, investigate native libraries, CPU instructions, and timeouts rather than blaming the manifest.
7. Rebuild the variant, capture the new digest, re-test, and assemble a new release index.

A `scratch` image lacks `sh`, `readelf`, and `file`, so **never assume `docker exec ... sh` will work**. Inspect binaries at the builder stage or externally rather than stuffing debug tools into final production images.

### 13.5. ARM Runner Fails While QEMU Runner Passes

Take this seriously: QEMU emulation can mask timing, syscall, or CPU differences; native runners have real filesystems/kernels/libc/CPU features; or builder cache/source/toolchain drift occurred.

Actions:

- Compare source SHA, Dockerfile digest, base image digest, and toolchain versions.
- Inspect ARM runner CPU model, kernel, Docker Engine, and cgroup config.
- Re-run the **exact index digest** in both environments.
- Check which tests actually executed on ARM versus merely cross-compiling.
- Never override a native ARM failure with an earlier green QEMU run.

### 13.6. Multi-Arch Builds Pass Yet CI Merge Fails

Diagnose:

- Missing digest file: `upload-artifact`/`download-artifact` path/pattern mismatch or job failed to export output.
- Colliding digest filenames: source artifacts didn't belong to different platforms, or both jobs somehow emitted the same digest.
- Source manifest deleted prematurely by aggressive registry GC/retention.
- Sources not in the same/compatible registry/repository for `imagetools create`.
- Missing registry auth in the **merge job** even though build jobs logged in.
- Buildx/media type/attestation incompatibility with target registry.
- Target tag protected by an immutability policy forbidding overwrites.

**Never "fix" merge by rebuilding both variants inside the merge job on the merge runner's arch.** Fix digest handoff or registry permissions; if a rebuild is needed, rerun the per-platform jobs cleanly as a new release.

## 14. Evidence-Backed CI/CD Release Process from Commit to Deployment

### 14.1. Ten-Step Runbook

1. **Define supported platforms** and deployment node mappings; never publish uncontracted architectures.
2. **Verify build environment**: runner labels, real CPUs, BuildKit drivers, QEMU/native/cross support.
3. **Freeze source and dependencies**: commit SHA, Dockerfile, lockfiles, base image policy.
4. **Build/test each variant**: compile for exact `TARGETOS`/`TARGETARCH` and run native runtime smoke tests.
5. **Scan each variant**: vulnerabilities/SBOM, secret/config controls, licenses/provenance per policy.
6. **Push artifacts by digest**, preventing jobs from racing on one release tag.
7. **Merge the image index** once both manifests are in the registry; record the exact final index digest.
8. **Pull/test the published artifact by index digest** on native x86/ARM runners and staging node pools.
9. **Promote after approval**: tag version/stable once, sign/attest as needed; deploy by digest.
10. **Observe and record**: replicas, node architectures, logs/health, rollback reference, new advisory alerts.

### 14.2. Minimum Quality Gates

| Gate | Pass Condition | On Failure |
| --- | --- | --- |
| Runner architecture | `uname -m` matches target mapping | Block; fix runner |
| Builder capability | Buildx supports target/platform/build strategy | Block; fix builder |
| Source consistency | Both jobs use same source SHA/dependency policy | Block; rebuild together |
| Per-arch build | Both amd64/arm64 builds succeed | Block |
| Per-arch smoke | HTTP/app reports exact platform on native runners | Block |
| Registry publication | Manifest digests exist in pullable repository | Block |
| Merge completeness | Exactly two source artifacts for two-platform requirement | Block |
| OCI index metadata | Contains amd64 + arm64 descriptors | Block |
| Published runtime | Pull/run by **index digest** passes on both native runners | Block |
| Supply-chain policy | Scans/provenance/signatures/credentials comply | Block or approved exception |
| Deploy health | App ready and business checks pass | Rollback/incident triage |

**Never allow promoting `stable` when native ARM tests fail**, even if index metadata and AMD64 smoke tests passed. If budget/infra limits CI to x86 only, explicitly scope down support or secure formal sign-off rather than claiming dual-arch verification.

### 14.3. Auditable Release Evidence Record

~~~yaml
release:
  source_commit: "<full-git-sha>"
  image: "ghcr.io/example-org/multiarch-lab"
  candidate_tag: "<full-git-sha>"
  index_digest: "sha256:<real-index-digest>"
  platforms:
    linux/amd64:
      manifest_digest: "sha256:<amd64-manifest-digest>"
      build_runner: "native x86-64 runner id"
      smoke_test: "passed"
    linux/arm64:
      manifest_digest: "sha256:<arm64-manifest-digest>"
      build_runner: "native AArch64 runner id"
      smoke_test: "passed"
  validation:
    index_verified: true
    published_native_runtime_tested: true
    sbom_and_vulnerability_policy: "passed per platform"
    approval: "<review reference>"
  deployment:
    image_reference: "ghcr.io/example-org/multiarch-lab@sha256:<index>"
    status: "pending"
~~~

This is a **report template**, not a Docker config file, and `passed` values must never be assumed real. CI fills it from live results; placeholders must never enter deployment manifests. Protect internal runner/network details and exclude secrets.

### 14.4. When Production Runs Both x86 and ARM

Observe **both node pools** during rollout, e.g.:

~~~text
amd64 nodes -> selected manifest A -> app health + business test
arm64 nodes -> selected manifest B -> app health + business test
~~~

Seeing 5/5 healthy replicas overall does not prove both node architectures are covered; the scheduler might have placed all replicas on amd64 if arm64 nodes were cordoned or placement rules skewed. Where ARM is required, canary/testing must include live ARM nodes.

### 14.5. Managing Re-Releases from the Same Commit

Rebuilding the same Git SHA with updated toolchains/bases/BuildKit can produce a **new index digest**. Never equate two artifacts merely because "source commit matched". Assign distinct build identities or release attempts, record the new index digest, and re-test.

When version tags are immutable, never overwrite them to ship a security dependency patch; bump the patch version, preserve rollback records, and publish the new index digest.

## 15. Real-World Cases: Picking Runners and Publishing Correctly

### Case 1 — Both Jobs Push Successfully Yet Tag Keeps Only arm64

**Scenario:** AMD64 job runs `docker buildx build --platform linux/amd64 --tag myapp:1.0 --push`; ARM job runs `--platform linux/arm64 --tag myapp:1.0 --push` in the same repo.

**Explanation:** each job wrote a **single-platform manifest to the same mutable tag**; the later job overwrote the earlier one. Green status in both jobs does not prove a multi-platform index exists.

**Fix:** push **by digest** or temporary per-arch tags, wait for both artifacts, assemble the final index via `imagetools create`, then inspect and test each variant.

### Case 2 — Index Has arm64 Yet Entrypoint Hits `exec format error`

**Scenario:** Dockerfile:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server .

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

The builder stage always compiles for `BUILDPLATFORM`. Exporting `linux/arm64` from an amd64 builder leaves an x86-64 binary if `GOOS`/`GOARCH` were not set for the target.

**Fix:** add `ARG TARGETOS`, `ARG TARGETARCH` and set compile env vars, or build in a native target stage. Test the **final image** on native ARM, not just metadata.

### Case 3 — AMD64 CI Runs Go Tests Yet Cannot Claim ARM Tests Passed

**Scenario:** `go test ./...` runs on `ubuntu-24.04`; ARM cross-builds cleanly and the pipeline marks `amd64 and arm64 tested`.

**What's wrong?** Tests **executed on amd64**, never on ARM runtime. Cross-compilation produces a binary without testing ABI, native libraries, or target CPU behavior.

**Fix:** run smoke/integration checks on `ubuntu-24.04-arm` or an authorized native ARM runner, storing logs/results per `platform`.

### Case 4 — QEMU Build Takes 35 Minutes vs. 5 Minutes Native ARM

Header numbers are **illustrative estimates**. When heavy compilation or decompression runs under QEMU, severe slowdowns are expected.

**Investigate:** check BuildKit plain logs/timings to see which stages run emulated vs. native, cache hit/miss rates, and runner CPU/RAM. **Fix:** pin builder stages to `BUILDPLATFORM` with cross-compilation where applicable, or use native ARM runners/build nodes.

Never turn off tests just to speed up the pipeline; optimize the actual bottleneck.

### Case 5 — arm64 Job Never Schedules

**Scenario:** workflow specifies `runs-on: ubuntu-24.04-arm`, yet the org lacks runner entitlement/quota or the runner image is temporarily unavailable.

**Fix:** verify GitHub-hosted runner entitlements for your repo/plan and org policy; fall back to hardened self-hosted ARM or managed builders. If temporarily falling back to QEMU, **explicitly document the reduced test assurance**.

**Never** change `runs-on` to `ubuntu-latest` while keeping the job named `native-arm-test`.

### Case 6 — Builder Claims arm64 Support Yet `RUN` Fails

**Scenario:** `docker buildx inspect` lists arm64, yet executing an ARM binary in a Dockerfile `RUN` on an x86 builder throws `exec format error`.

**Possible causes:** misconfigured QEMU/binfmt registration on builder host, BuildKit distribution missing emulator, or invalid binary. Listing `Platforms` does not guarantee every runtime instruction executes cleanly.

**Fix:** check builder driver/worker and binfmt setup in an authorized environment, or switch to native nodes/cross-compilation; never enable `--privileged` across all CI jobs blindly.

### Case 7 — Docker Buildx Push Succeeds Yet `docker images` Shows No Tag

**Scenario:** Buildx `docker-container` driver with `--push`.

**Expected behavior.** Output lives in the registry, not automatically loaded into the local Docker Engine store. Use `docker buildx imagetools inspect` and `docker pull --platform`; never assume push failed just because `docker image ls` lacks the tag.

### Case 8 — Merge Creates Index Yet Output Shows `unknown/unknown`

**Scenario:** `imagetools inspect` shows `linux/amd64`, `linux/arm64`, plus `unknown/unknown` entries.

**Likely explanation:** BuildKit SBOM/provenance attestation manifests embedded in the index. Not automatically a "corrupted CPU architecture". Inspect raw manifest descriptors/media types to confirm both runtime platforms and attestation policies.

**Never** strip attestations just to make output "look cleaner" when supply-chain policy requires them.

### Case 9 — GitHub Actions Cache Export Fails with Legacy API Shutdown

**Scenario:** older self-hosted runner's Buildx/BuildKit uses GitHub Actions cache API v1. Prior builds worked; cache exporter now rejects it.

**Fix:** upgrade Buildx/BuildKit/docker builder setup per Docker docs for API v2; verify whether the image artifact pushed successfully, and decide per policy whether to fail or skip cache export. Never confuse cache export failure with missing image if the registry artifact published, yet let release gates decide explicitly.

### Case 10 — Registry Returns Unauthorized Only on the ARM Runner

**Scenario:** amd64 job pushes cleanly, while arm64 job fails pulling a private base image or pushing output.

**Cause:** each job runs on a separate runner without shared Docker login/config. The ARM runner may lack network routes, CAs, token scopes, or secret propagation present on amd64.

**Fix:** configure login/CA/trust per job accessing the registry; use repository-scoped tokens; never pass raw `~/.docker/config.json` through public artifacts.

### Case 11 — CI Merge Grabs a Digest from a Previous Build

**Scenario:** artifacts downloaded with overly broad patterns, names unpinned to workflow run, or a job re-run picks up stale outputs from another release.

**Consequence:** index contains two platforms from **different source commits**. Cannot be considered a synchronously tested release.

**Fix:** scope internal artifact handoffs strictly per workflow run, record digest + source SHA + platform, validate source provenance, and merge only when both components belong to the same release attempt.

### Case 12 — ARM Node Reports `SIGILL` Even Though `/platform` Returned arm64

**Scenario:** arm64 binary compiled with CPU instructions absent on older ARM hardware; tag/index metadata look valid.

**Explanation:** `arm64` covers a broad baseline without guaranteeing optional CPU extensions (just as `amd64` has microarchitecture levels).

**Fix:** define minimum CPU baselines in the release contract, tune compiler `GOAMD64`/ARM flags or native library options, and test on representative minimum hardware. Never assume the newest ARM runner represents every production ARM node.

### Case 13 — Build Succeeds Yet arm64 Image Fails on Python Native Extension

**Scenario:** Dockerfile copies `site-packages` or `node_modules` from an amd64 builder into an ARM runtime stage, leaving x86-64 `*.so` files inside an arm64-labeled image.

**Fix:** install/build dependencies for the exact target platform using matching architecture wheels/binaries or a native node; inspect shared libraries in the final image. Setting `--platform` alone is insufficient.

### Case 14 — Single amd64 Runner Tries to `--load` Both Variants

**Scenario:** Buildx `docker-container` builder runs `--platform linux/amd64,linux/arm64 --load` against a Docker Engine with the classic image store.

**Cause:** classic image store/exporter cannot load multi-platform indexes this way. **Fix:** use `--push` to publish, or `--load` one single-platform variant at a time for local testing; if local multi-arch storage is needed, evaluate and test the containerd image store.

### Case 15 — Index Published Properly Yet Kubernetes/Swarm Schedules Only on x86

**Scenario:** CI published amd64 and arm64; deployment shows all replicas healthy, yet ARM nodes run zero tasks due to placement rules or node availability.

**Conclusion:** both variants exist, yet **production ARM runtime** remains unproven. Audit scheduler/node labels, affinity, taints/constraints, container/image IDs, and run an ARM canary before declaring architecture migration complete.

### Case 16 — `stable` Tag Overwritten by an Older Pipeline

**Scenario:** slower release job A for an older commit finishes after newer release job B; A pushes `:stable` last.

**Consequence:** mutable registry tag regresses to the older release while the newer dashboard still shows green.

**Fix:** use commit-SHA candidate tags, serialize promotion per branch/environment, verify source index digests, and enforce immutable version tags. Never let per-platform build jobs update `stable`.

### Case 17 — Base Image Updated Between Two Asynchronous Runners

**Scenario:** runners build from a mutable base tag that updated mid-hour; amd64 pulled before the update while ARM pulled afterward and got a different security patch.

**Assessment:** artifacts share a source commit yet diverge in base dependencies/metadata. Pin the base image index digest/lockfile/toolchain and verify per-platform manifests, especially for provenance/compliance.

**Never demand matching layer digests across platforms**: distinct architectures naturally produce different binaries and layers even from the same base image index.

### Case 18 — One Platform Fails Security Scan While Deployer Needs Only x86

**Scenario:** native ARM scan hits a blocking vulnerability while x86 passes. Someone proposes tagging multiarch anyway so x86 production can proceed.

**Decision:** if the tag/release contract promises both amd64 and arm64, **block promotion** until ARM is fixed or receives properly authorized, scoped risk acceptance. If releasing x86 only, narrow the contract/tag and announce clearly rather than pretending multi-arch is verified.

## 16. Practical Exercises and Understanding Checks

### Exercise A — Distinguish Runner, Builder, and Target Platform

Given:

~~~text
GitHub runner: ubuntu-24.04  (x86_64)
Buildx selected builder: remote ARM64 BuildKit worker
Dockerfile builder stage: FROM --platform=$BUILDPLATFORM
Command: docker buildx build --platform linux/amd64,linux/arm64
Deployment: heterogeneous Linux cluster
~~~

Determine:

1. Whose architecture does `uname -m` on the runner reflect?
2. Which environment does `BUILDPLATFORM` inside the Dockerfile represent?
3. What values does `TARGETARCH` take for each variant build?
4. When might the builder need a cross-compiler or QEMU?
5. Why does a green build not prove both variants passed runtime tests?
6. What data must the release record to audit actual native runners?

### Exercise B — Build the Dual-Architecture Go Lab Yourself

Following Section 5, create `go.mod`/`main.go`/Dockerfile/`.dockerignore` on a lab host:

1. Build `linux/amd64` with `--load` on a suitable runner.
2. Run on a loopback port and test `/healthz` and `/platform`.
3. Build `linux/arm64` on native ARM (or QEMU if x86-only, **documenting how it was tested**).
4. Inspect `Os/Architecture` image metadata.
5. Explain why `FROM scratch` lacks a shell and CA bundle and how that affects real applications.
6. Intentionally omit `GOOS`/`GOARCH` in a **lab branch**, build an arm64 variant on an x86 builder, and predict the error—never push the broken variant to a protected release tag.
7. Fix the Dockerfile, rebuild, and re-test until passing.

**Criterion:** results must include live logs/`/platform` output from the final image, not just "ran `docker buildx build`".

### Exercise C — QEMU or Native?

Given three workloads:

| Workload | Characteristics | Decision Questions |
| --- | --- | --- |
| 20 MB stdlib Go API | CGO disabled, fast compile | Cross-build + ARM test, or is QEMU enough? |
| C++ media codec | Heavy build, SIMD/native libs | Should native ARM CI be used? |
| Python ML app | Arch-specific wheels, GPU/runtime constraints | Which target host/hardware must run tests? |

Pick a strategy, state **costs and limits**, and define per-architecture pass criteria. Never assume from one Dockerfile line that all native dependencies cross-compile cleanly.

### Exercise D — Diagnose a Two-Job Tag Race

Timeline:

~~~text
08:00  build-amd64 -> push repo/app:1.0.0
08:01  build-arm64 -> push repo/app:1.0.0
08:03  push-amd64 done
08:05  push-arm64 done
08:06  docker buildx imagetools inspect repo/app:1.0.0
       only linux/arm64
~~~

Answer:

1. Why did both jobs succeed yet the release is not multi-arch?
2. How does `push-by-digest=true` help?
3. Which dependencies must the merge job wait for?
4. Why must `merge` inspect the index after creating it?
5. Which CI policy prevents other workflows from overwriting `stable`?

### Exercise E — Walk Through the Native Matrix Pipeline

Read Section 8's workflow and explain:

- Runner labels for x86 and ARM, and how native CPU is verified.
- Why `buildx --load` builds **only one platform** during the smoke test.
- Why Docker login repeats in every job needing registry access.
- How artifact digests are created, saved, and passed.
- Why `merge` does not re-run the compiler.
- Difference between `steps.build.outputs.digest` and `merge.outputs.index_digest`.
- Why `verify-published` must pull by **index digest**.
- What must happen if the ARM digest artifact is missing or the ARM smoke test fails?

### Exercise F — CI Release and Security Boundaries

An organization wants to run a workflow holding `packages:write` and a registry password on all fork pull requests, while using a self-hosted ARM runner with a Docker socket connected directly to the internal network.

Assess the risks and design:

1. Separation of PR validation from protected build/push.
2. Approval conditions and scoped registry permissions.
3. Runner isolation/ephemeral hosts and Docker daemon exposure controls.
4. BuildKit secret mounts and keeping secrets out of `ARG`.
5. Cache poisoning protections and registry cache write policies.
6. Storing provenance/SBOMs and verifying signatures before deploy.

### Exercise G — Index Exists Yet ARM Fails to Run

Given:

~~~text
Index: linux/amd64 present, linux/arm64 present
AMD64 /platform: linux/amd64
ARM64 docker run: exec format error
Dockerfile builder stage: FROM --platform=$BUILDPLATFORM
Go build command: go build -o /out/server .
~~~

Provide:

1. Primary hypothesis.
2. Exact command update passing `TARGETOS/TARGETARCH` to the compiler.
3. Tools to inspect ELF Machine and runtime architecture.
4. Why patching manifest metadata is insufficient.
5. Why a **new index with a new digest** must be published after fixing.

### Exercise H — Test Design for Mixed-Architecture Production

A production cluster runs 60% amd64 and 40% arm64 replicas. Design:

- Native smoke test matrix **for both architectures**.
- Dedicated integration tests where the app uses files/native libraries.
- Per-node-type canary checks plus readiness/scheduler verification.
- Per-arch error rate, latency, and memory monitoring.
- Rollback thresholds when only ARM fails.
- Registry/image digest inventory and rollback artifacts.
- When promotion must block even though x86 passed.

### Exercise I — Cache and Cost Trade-Offs

A QEMU pipeline takes 40 minutes; a native matrix takes 8 minutes across two runners plus 3 minutes for merge/tests (**illustrative numbers**). Explain:

1. How to compare wall-clock latency vs. compute cost.
2. How cache hit/miss rates and registry egress shift the trade-off.
3. Why cache `scope` should be split by platform.
4. On `type=gha` cache backend API v1 errors, what is the right fix?
5. If a job lacks cache write rights, what does `ignore-error=true` do?
6. When native runners are unavailable, can you change the label to x86 and still call it `ARM-native`?

### Exercise J — Construct an Auditable Release Manifest and Evidence Record

Draft a report table for:

~~~text
Source commit:      <real sha>
Image index digest: sha256:<real hash>
Platforms:          linux/amd64, linux/arm64
AMD64 manifest:     sha256:<real hash>
ARM64 manifest:     sha256:<real hash>
Tests:              native amd64 pass / native arm64 pass
SBOM/scan:          per platform
Approval:           accountable owner
Deployment:         by index digest
~~~

Explain why source commit SHA **cannot replace** the image index digest, and why the AMD64 manifest SHA cannot represent the entire multi-arch index.

### Exercise K — Extending to `linux/arm/v7`

A product wants to add a 32-bit ARM edge device.

1. Does `linux/arm64` already cover `linux/arm/v7`?
2. How do `GOARCH=arm` and `GOARM` relate?
3. What risks exist testing on real ARM32 hardware vs. emulation?
4. Does your base image provide a `linux/arm/v7` variant?
5. If no native runner exists, how should the support commitment be documented?
6. How must the CI index gate change to enforce all three platforms?

### Exercise L — Correct Behavior When One Platform Artifact Is Missing

Given per-platform jobs:

~~~text
amd64 build + smoke pass + push digest pass
arm64 build pass, smoke failed, push canceled
merge job: two digests required
~~~

Recommend the proper pipeline outcome, release tag status, and issue tracking action. Should `:1.2.3` publish amd64-only? Should `merge` reuse an arm64 digest from an earlier run? Under what conditions could a product **intentionally** release a separate single-platform tag with explicitly documented support scope?

**Criterion:** never downgrade a two-platform release contract into "one platform is good enough to publish" just to clear the gate.

## 17. Multi-Architecture Image Release Checklist

| Category | Review Question | Evidence |
| --- | --- | --- |
| Supported platforms | Explicit list of target `OS/arch/variant`s? | Release contract/target hosts |
| Node inventory | Production runs amd64/arm64, ARM32/Windows? | Docker/cluster node inventory |
| Runner mapping | Each build/test job runs on matching runner arch? | `runs-on` and `uname -m` |
| Builder identity | Buildx builder, driver, nodes, and platforms suitable? | `docker buildx ls/inspect --bootstrap` |
| Strategy | Native/QEMU/cross-compile chosen deliberately? | CI design record |
| Cross-compiler | `TARGETOS/TARGETARCH` used properly in Dockerfile? | Dockerfile/config review |
| Build stage | `FROM --platform=$BUILDPLATFORM` emits target binary? | Go/C toolchain logs, artifact inspection |
| Runtime stage | Final image has needed loaders/libs/shells/certs? | Final image smoke/ABI checks |
| Source consistency | Variants built from same commit/lockfile/base policy? | CI run/commit/provenance |
| Base image | Base image offers variants for all targets? | Base OCI index/repository digests |
| Registry | All CI runners and deploy nodes can pull? | Read-only pull tests/CAs |
| Registry permissions | Push token least-privileged and time-bounded? | CI secret/registry ACL review |
| PR security | Untrusted code never runs with protected push secrets? | Workflow triggers/permissions |
| Runner security | Self-hosted runners isolated without Docker API exposure? | Runner hardening review |
| Cache | Scoped by arch and compatible Cache API version? | Cache keys/BuildKit logs |
| Build tests | Both variants build cleanly? | Per-platform CI job results |
| Native runtime | Tested on native x86 and ARM runners? | `/platform`/app logs |
| Per-arch scan | SBOM/vulnerability scans cover all variants? | Per-manifest-digest reports |
| Push strategy | Jobs avoid racing on one final tag? | `push-by-digest` logs |
| Digest handoff | Both source digests belong to the same run/commit? | Artifact metadata/provenance |
| Merge | Merge job awaits **all** per-platform jobs? | `needs`/gate |
| Index metadata | Index contains `linux/amd64` and `linux/arm64`? | `imagetools inspect --raw` |
| Index digest | Final immutable index digest captured? | `imagetools create --metadata-file` |
| Published runtime test | Both native runners pull/test the **index digest**? | `verify-published` job logs |
| Attestations | SBOM/provenance/signatures scoped properly? | Artifacts/policy report |
| Promotion | Promoted only after all tests and approvals? | Release gate/audit |
| Tags | Version tags protected against concurrency/overwrite? | Registry immutability/CI lock |
| Deployment | Deploys point to **index digest**, not local image ID? | Deployment manifest |
| Canary | Live validation on every CPU node type? | Scheduler/traffic results |
| Observability | Metrics/logs broken down by architecture? | Dashboards/alerts |
| Rollback | Old indexes retained and schema/data compatible? | Registry retention/rollback test |
| Documentation | Owners, source SHA, toolchain, digests, exceptions logged? | Release report |

### 17.1. Quick Solution Selection Table

| Scenario | Good Starting Choice | Must-Verify Check |
| --- | --- | --- |
| Simple PoC, one x86 laptop | Buildx + QEMU + `--push` | Index has all variants; note ARM runtime test limits |
| Cross-compilable Go stdlib | `BUILDPLATFORM` + `TARGETARCH` | Native ARM smoke test even if compiled on x86 |
| Heavy C++/Python native extensions | Native build runners/build nodes | ABI/wheels/shared libs and live target tests |
| CI with both GitHub-hosted runner types | Matrix `ubuntu-24.04` and `ubuntu-24.04-arm` | Both jobs push by digest; merge + native verify |
| Simplified distributed CI build | Managed/reusable Docker builder workflow | Runner mapping, registry rights, native tests |
| Self-hosted private network CI | Native multi-node BuildKit builder | Daemon auth/TLS, secrets/caches, scheduling |
| Mixed x86/ARM cluster | Deploy by index digest, per-arch canary | Every node type can run its variant |
| One arch remains untested | Keep as candidate/blocked release | Never promote as multiarch-supported |

### 17.2. Four Essential Read-Only Commands

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker buildx imagetools inspect IMAGE_REF
docker buildx imagetools inspect --raw IMAGE_REF
~~~

Combine with `uname -m` on every runner and `docker pull --platform` on every native target for the complete picture. Replace **IMAGE_REF** with a real registry reference; inspection commands never substitute for application testing.

## 18. Key Takeaways and Summary

| Statement | True or False? | Explanation |
| --- | --- | --- |
| `--platform linux/amd64,linux/arm64` alone guarantees valid binaries on both | **False** | Requires compiler/ABI/runtime verification |
| Runner `uname -m` is always the remote BuildKit worker's arch | **False** | CLI runner and builder can be different machines |
| `BUILDPLATFORM` always equals `TARGETPLATFORM` | **False** | Cross-compilation/emulation intentionally separates them |
| QEMU building arm64 means tests ran natively on ARM | **False** | Emulation is not native execution |
| `FROM --platform=$BUILDPLATFORM` needs `TARGETOS/TARGETARCH` when cross-compiling Go | **True** | Compiler defaults to host arch unless target is set |
| Two jobs pushing `:latest` automatically merge into an index | **False** | Last writer overwrites with a single-platform tag |
| Pushing by digest then merging the index prevents tag races | **True** | One job publishes the final tag atomically |
| Index digest equals the amd64 manifest digest | **False** | Index and child manifests are distinct objects |
| `docker image inspect .Id` is the multi-platform index digest | **False** | Usually the local config digest |
| `docker-container` builder `--push` does not auto-load multiarch locally | **True** | Registry exporter differs from local image store |
| `arm64` in image index means arm64 startup passed | **False** | Metadata does not prove executable/runtime health |
| `unknown/unknown` always means a corrupted architecture | **False** | Often attestation manifests |
| `go test` on x86 runner proves ARM tests pass | **False** | Runtime checks must cover the target architecture |
| Native ARM runners building and smoke-testing raise confidence | **True** | Exercises real target CPU and runtime |
| Passing pre-push makes pulling back from registry unnecessary | **False** | Final published digest/index still needs verification |
| GitHub Actions cache and registry push share the same write rights | **False** | Cache service enforces separate permissions |
| SBOM and provenance automatically prove image safety | **False** | Vulnerability analysis and runtime validation remain required |
| Promote `stable` when ARM fails and x86 passes despite dual-arch contract | **False** | Block or formally amend the contract via approval |
| Multi-arch releases use immutable tags and deploy by index digest | **True** | Eliminates ambiguity and clarifies rollback |

**Conclusion:** To **release a multi-architecture image from appropriate runners**, begin with the **OS/CPU matrix your product commits to support**. Pick BuildKit/QEMU, native runners, or cross-compilers to fit the workload; configure Dockerfiles to emit exact `TARGETOS`/`TARGETARCH` binaries; test on **native targets** where required; push manifests by digest to prevent tag races; assemble **one OCI image index** and inspect its platform descriptors; pull and smoke-test the **exact published index digest** before promotion/deployment. That is the difference between a build that merely "has two `--platform` flags" and a multi-arch release that is auditable, roll-backable, and reliable in production.

### Official References

- [Docker Build: Multi-platform builds — QEMU, native nodes, and cross-compilation](https://docs.docker.com/build/building/multi-platform/)
- [Docker Build: Build variables, BUILDPLATFORM/TARGETOS/TARGETARCH](https://docs.docker.com/build/building/variables/)
- [Docker Build: Multi-platform images with GitHub Actions](https://docs.docker.com/build/ci/github-actions/multi-platform/)
- [Docker Build: Configure multi-node Buildx builders](https://docs.docker.com/build/ci/github-actions/configure-builder/)
- [Docker Build: Buildx build CLI and exporters](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker Build: Buildx inspect](https://docs.docker.com/reference/cli/docker/buildx/inspect/)
- [Docker Build: Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Build: Buildx imagetools create + metadata-file](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/)
- [Docker Build: docker-container driver](https://docs.docker.com/build/builders/drivers/docker-container/)
- [Docker Build: Cache management with GitHub Actions](https://docs.docker.com/build/ci/github-actions/cache/)
- [Docker Build: GitHub Actions cache backend/API](https://docs.docker.com/build/cache/backends/gha/)
- [Docker Build: Registry cache backend](https://docs.docker.com/build/cache/backends/registry/)
- [Docker Build: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Build: Build attestations, SBOM, and provenance](https://docs.docker.com/build/metadata/attestations/)
- [Docker Build: Source/date reproducibility](https://docs.docker.com/build/ci/github-actions/reproducible-builds/)
- [GitHub Docs: GitHub-hosted runner labels and ARM64](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [GitHub Docs: Workflow syntax — jobs, strategy.matrix, and permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [Docker: docker/build-push-action](https://github.com/docker/build-push-action)
- [Docker: docker/setup-buildx-action](https://github.com/docker/setup-buildx-action)
- [Docker: docker/setup-qemu-action](https://github.com/docker/setup-qemu-action)
- [GitHub: actions/upload-artifact](https://github.com/actions/upload-artifact)
- [GitHub: actions/download-artifact](https://github.com/actions/download-artifact)
- [Go: Release history and supported versions](https://go.dev/doc/devel/release)
