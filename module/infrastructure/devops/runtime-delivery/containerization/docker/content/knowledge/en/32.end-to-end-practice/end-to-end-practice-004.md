# Converting a Single-Stage Build to a Multi-Stage Build

## 1. Scenario: A Docker Image Runs Properly but Carries the Entire Build Environment

A development team has a Dockerfile with the following steps: install the compiler, download dependencies, copy source code, compile, and run the application. The container works, yet the final image still contains the compiler, source code, package caches, and many tools only needed during the build.

Diagram of a **single-stage build**:

```text
Source code ──► Single-stage Dockerfile
                  ├── Base image with compiler
                  ├── Build dependencies
                  ├── Source files
                  ├── Generated binary
                  └── Runtime container runs in the same filesystem
```

When every step lives in a single stage, the exported image at the end typically retains all build-tool layers unless the Dockerfile manually cleans up. Running `RUN rm -rf /...` in a subsequent layer **does not necessarily reclaim bytes that already exist in an earlier layer**. Moreover, compilers and package managers are unnecessary inside the runtime of many applications.

A **multi-stage build** lets you separate artifact creation from the image used to run it:

```mermaid
flowchart LR
    S["main.go"] --> B["Build stage: Go toolchain"]
    B --> A["/out/server - executable"]
    A --> R["Runtime stage: FROM scratch"]
    R --> I["Final image: binary + metadata"]
    T["Go compiler + build cache"] -. "Not COPY'd" .-> X["Excluded from runtime image"]
```

This practice uses a Go standard library HTTP application to produce a binary that can run without the Go compiler at runtime. We will keep application behavior identical, convert the Dockerfile from one stage to two stages, compare the outputs, and verify healthchecks, user permissions, image sizes, and deployment risks.

Within `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this example connects Dockerfiles, BuildKit/Buildx, image layers, security, multi-platform builds, CI/CD, resource management, and troubleshooting.

### 1.1. Lesson objectives

After completing this lesson, you can:

1. Explain why a single-stage image may contain build toolchains and files unnecessary at runtime.
2. Use multiple `FROM` statements, name stages, and use `COPY --from` properly.
3. Choose an appropriate runtime base such as `scratch`, slim, or distroless according to application requirements.
4. Compile a Go static binary for the target OS/architecture using BuildKit.
5. Preserve HTTP behavior, readiness/healthchecks, and stop signals when switching images.
6. Compare image sizes, layers, configs, and which components are present/absent in runtime.
7. Avoid runtime errors when shells, CA certificates, dynamic libraries, or timezone data are absent.
8. Integrate this verification into a build/test/scan/publish/deploy pipeline.

### 1.2. Completion criteria

The conversion is considered successful when:

- Application source **is not modified** to hide a Dockerfile bug.
- Single-stage and multi-stage return identical responses for `/`, `/live`, and `/ready`.
- The new container runs under a non-root UID.
- Healthchecks on both images reach `healthy` within a reasonable probe period.
- The multi-stage runtime image contains no Go compiler or shell from the builder.
- Image sizes are measured with tools, not guessed as percentages.
- No unnecessary secrets/source/build cache are placed into runtime.
- You can identify which image is deployed and have a rollback path if regressions appear.

## 2. Multi-Stage Mechanism in Dockerfiles

A Dockerfile can contain multiple `FROM` instructions. Each `FROM` begins a new build stage, creating a fresh filesystem and environment to execute subsequent instructions.

```dockerfile
# Illustrates the principle; not yet the complete lab Dockerfile.
FROM golang:1.26-alpine AS build
WORKDIR /src
COPY main.go .
RUN mkdir -p /out && go build -o /out/server main.go

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

Here:

- `build` contains the Go toolchain, source code, and compiler.
- `runtime` starts from the empty filesystem of `scratch`.
- `COPY --from=build` copies only the **specified artifact**, not the builder's entire root filesystem.
- The final image defaults to **the last stage**, unless `--target` is passed at build time.
- Builder layers may remain in the build cache on the builder machine, but **do not automatically belong to the pushed runtime image**.

**Key distinction:** "The compiler is not in the runtime image" **does not** mean "the compiler/build cache has been erased from the runner machine." Docker/BuildKit manages cache separately; cleaning cache is a separate operational concern, especially on shared CI runners.

### 2.1. Stage names are more reliable than numeric indices

```dockerfile
FROM golang:1.26-alpine AS build
# ...
FROM scratch AS runtime
COPY --from=build /out/server /server
```

Using `--from=build` instead of `--from=0` keeps the Dockerfile independent of stage numbering if you later insert a `test` or `assets` stage ahead of it.

Stage names exist only inside the Dockerfile; the runtime image contains none of the builder's source unless you copy it intentionally.

### 2.2. `--target` is useful for testing the builder

```bash
# Template: requires Dockerfile.multi to exist as in the lab.
docker buildx build --target build \
  -f Dockerfile.multi -t e2e-msb:build-stage --load .
```

This command exports the **build stage** for inspection/debugging. That image contains the toolchain, so **it is not a production runtime image**. In real CI, the build stage can also hold temporary credentials, source, or artifacts; export builder images only when genuinely needed and under control.

### 2.3. Not every application should use `scratch`

`scratch` has a nearly empty filesystem—no shell, package manager, CA bundle, timezone database, or dynamic linker. It fits when the binary is static and all runtime dependencies are explicitly accounted for.

| Runtime base | Advantages | What to verify |
|---|---|---|
| `scratch` | Minimal files, no package manager/shell | Static binary, numeric user, CA/timezone, external container debugging |
| Distroless runtime | Focused on needed runtime libraries, minimal tools | Match language/libc/architecture variant; harder debugging |
| Alpine runtime | Small, includes package manager and musl libc | libc compatibility, packages/certificates, patch updates |
| Debian/Ubuntu slim | Easy compatibility with glibc and ops tools | Runtime footprint and package updates |
| Full SDK/toolchain image | Convenient for building and debugging | Compiler usually unneeded at runtime; larger attack surface |

**The goal is a correct, sufficient, and operable runtime**, not achieving the smallest possible image at all costs.

## 3. Lab Preparation

### 3.1. Prerequisites and limits

This lab assumes:

- Docker Engine is running **Linux containers** and Docker CLI can connect.
- Docker Buildx/BuildKit is available to build multi-stage Dockerfiles with automatic platform arguments.
- Ability to pull a base image like `golang:1.26-alpine`, or an equivalent base approved by your organization's policy.
- `curl` on the host to run smoke tests over a published port.
- Running in a lab/development Engine—**never deploy illustrative images to production**.
- Image/container names `e2e-msb:*`, `e2e-msb-single`, and `e2e-msb-multi` do not belong to other workloads.
- Host port `18084` is free; otherwise substitute another loopback port across all related commands.

Shell examples target POSIX shells (Linux, macOS, Git Bash/WSL). On Windows PowerShell, variable/post-check syntax may differ; Docker Engine still needs Linux container mode.

The `golang:1.26-alpine` tag in this document is an example that can be replaced with a **supported and vetted version**. Tags can mutate; production should pin base images by actual digest. Never use a fabricated digest.

### 3.2. Directory structure

```text
multi-stage-lab/
├── .dockerignore
├── main.go
├── Dockerfile.single
└── Dockerfile.multi
```

These are files **learners create in their own exercise directory**; the Markdown lesson is a guide and does not generate these files in the curriculum repository.

### 3.3. `.dockerignore` file

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
dist/
build/
coverage/
```

`.dockerignore` prevents sending unrelated or sensitive files into the Docker build context. It differs from `.gitignore`: files ignored by Git can still enter the Docker context unless excluded by `.dockerignore`.

In the lab, only `main.go` is needed. Both Dockerfiles are passed via `-f`; BuildKit reads the Dockerfile through the build frontend without requiring it to be copied into runtime.

### 3.4. `main.go` file: an HTTP service with built-in healthcheck

```go
package main

import (
    "context"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    // Healthcheck runs using the same binary, without starting a new server.
    if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
        client := &http.Client{Timeout: 2 * time.Second}
        response, err := client.Get("http://127.0.0.1:8080/ready")
        if err != nil {
            fmt.Fprintln(os.Stderr, err)
            os.Exit(1)
        }
        defer response.Body.Close()
        if response.StatusCode != http.StatusOK {
            fmt.Fprintln(os.Stderr, "unexpected status:", response.StatusCode)
            os.Exit(1)
        }
        return
    }

    mux := http.NewServeMux()
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "hello from multi-stage lab")
    })
    mux.HandleFunc("/live", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "live")
    })
    mux.HandleFunc("/ready", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintln(w, "ready")
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    stop := make(chan os.Signal, 1)
    signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
    go func() {
        <-stop
        ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("shutdown failed: %v", err)
        }
    }()

    log.Println("listening on :8080")
    if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
        log.Fatal(err)
    }
}
```

The app uses only the Go standard library and requires no separate database, registry, or cloud account. Endpoints:

| Endpoint | Expected result | Purpose |
|---|---|---|
| `GET /` | HTTP 200, `hello from multi-stage lab` | Application smoke test |
| `GET /live` | HTTP 200, `live` | Simple liveness |
| `GET /ready` | HTTP 200, `ready` | Simple readiness |
| `/server healthcheck` | Exit 0 when GET `/ready` returns 200; non-zero otherwise | Used as Docker HEALTHCHECK |

The lab has no external dependencies, so `/ready` only checks that the HTTP service responds. In production, readiness must reflect meaningful conditions for receiving traffic; an endpoint that always returns 200 is insufficient to assert database/cache readiness.

**Important detail:** Building the healthcheck into the Go executable itself solves the problem that `scratch` **has no `/bin/sh` or `curl`**. Do not write `HEALTHCHECK CMD curl ...` for a scratch image unless you copy `curl` and all its dependencies into runtime.

## 4. Initial Version: Single-Stage Dockerfile

Create `Dockerfile.single`:

```dockerfile
FROM golang:1.26-alpine

WORKDIR /app
COPY main.go .

RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" \
    -o /app/server /app/main.go

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/app/server", "healthcheck"]
ENTRYPOINT ["/app/server"]
```

### 4.1. Why is this single-stage build suboptimal for runtime?

- `FROM golang:1.26-alpine` provides the SDK/compiler to build.
- `COPY main.go .` places source code into the same filesystem.
- `RUN go build ...` creates the executable at `/app/server`.
- `USER 10001:10001` keeps the runtime process from running as UID 0, yet does not remove the compiler.
- The final image **is still built atop the entire golang image filesystem**, unless the Dockerfile performs other operations.

Even if you run `rm main.go` in a later `RUN`, the source can still exist in the previously recorded layer; **never copy secrets into the build context/image and try to delete them afterward to "clean up."**

### 4.2. Meaning of the Go flags

| Option | Why used in the lab |
|---|---|
| `CGO_ENABLED=0` | Avoids CGO/C-library dependencies in a pure Go program |
| `-trimpath` | Reduces build-path leakage in debug metadata |
| `-ldflags="-s -w"` | Strips symbol/debug information to shrink the executable; may omit data useful for debugging |
| `-o /app/server` | Specifies an explicit output binary path |

`CGO_ENABLED=0` **does not make every Go application automatically run on every OS/CPU**. If source or dependencies require CGO, the binary may fail to compile or behave differently at runtime; choose the right runtime base/libraries and actually test.

### 4.3. Build and inspect the single-stage image

Run inside `multi-stage-lab`:

```bash
docker context show
docker version

docker build \
  -f Dockerfile.single \
  -t e2e-msb:single \
  .

docker image inspect e2e-msb:single \
  --format 'ID={{.Id}} SizeBytes={{.Size}} User={{.Config.User}}'

docker history e2e-msb:single
```

If pulling the base image fails, resolve registry/network/CA issues before evaluating multi-stage techniques. Do not enable `insecure-registries` or disable TLS verification.

Do not treat a size number from an article as a rigid benchmark. Actual size depends on base image digest, Go version, architecture, builder, and output artifact.

### 4.4. Run the baseline application

```bash
# Only execute when the container name and host port are unused.
docker run --rm -d \
  --name e2e-msb-single \
  -p 127.0.0.1:18084:8080 \
  e2e-msb:single

curl -fsS http://127.0.0.1:18084/
curl -fsS http://127.0.0.1:18084/live
curl -fsS http://127.0.0.1:18084/ready

docker ps --filter name=e2e-msb-single
docker logs e2e-msb-single
```

Expect to receive respectively:

```text
hello from multi-stage lab
live
ready
```

Wait at least one healthcheck cycle and observe:

```bash
docker inspect e2e-msb-single \
  --format 'Status={{.State.Status}} Health={{.State.Health.Status}}'

docker exec e2e-msb-single /app/server healthcheck
```

Health status normally transitions to `healthy` after the probe succeeds. If Docker just started the container, status may temporarily be `starting`; do not immediately conclude failure.

**Networking note:** `curl` commands against `127.0.0.1:18084` assume a local Docker Engine or Docker Desktop forwarding to the host running `curl`. If the CLI targets a **remote Docker context**, host ports are published on **the daemon host**, not automatically on your laptop's localhost. In that case, test from the right host or use an approved network testing workflow.

### 4.5. Record the baseline before migrating

| Property | What to record |
|---|---|
| Image | `e2e-msb:single`, `.Id`, `.Size` |
| Runtime user | `.Config.User` must be `10001:10001` |
| HTTP | Status/body of `/`, `/live`, `/ready` |
| Health | `starting` then `healthy` per probe |
| Logs | `listening on :8080` |
| Lifecycle | Start/stop via Docker, clean exit |
| Build history | Source copy, build commands, and toolchain base |

After collecting the baseline, stop the old container to free the host port for the new image:

```bash
docker stop e2e-msb-single
```

Because the container was started with `--rm`, it is normally removed automatically after stopping. **Never run `docker rm -f` on a container name you are not sure belongs to the lab.**

## 5. Switching to a Multi-Stage Build: Keep Only the Executable in Runtime

Create `Dockerfile.multi`:

```dockerfile
# syntax=docker/dockerfile:1

# BuildKit uses the builder's architecture to run the compiler.
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY main.go .

# Compile a pure Go binary for the target OS/CPU the image will run on.
RUN mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/server /src/main.go

# A fresh runtime filesystem carrying no Go toolchain.
FROM scratch AS runtime
COPY --from=build --chown=10001:10001 /out/server /server

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=3 \
    CMD ["/server", "healthcheck"]
ENTRYPOINT ["/server"]
```

This is the **main lab Dockerfile after conversion**. It keeps the same `main.go` source, build flags, and HTTP port for direct comparison against the single-stage version.

### 5.1. What does the `build` stage do?

1. `FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build` starts the compiler stage on the builder's native platform instead of forcing the compiler inside a target-architecture image to run via emulation during cross-builds.
2. `ARG TARGETOS` and `ARG TARGETARCH` bring **BuildKit's automatic platform args** into stage scope for use in `RUN`.
3. `WORKDIR /src` and `COPY main.go .` bring the source to build into this stage.
4. `RUN mkdir -p /out ...` compiles a static Go executable to a deterministic path.

For default builds on Linux Engine with Buildx support, `TARGETOS` is typically `linux`; `TARGETARCH` matches the target platform such as `amd64` or `arm64`. With BuildKit, you do not need to set these manually when the build target is properly specified.

### 5.2. What does the `runtime` stage do?

1. `FROM scratch` initializes a nearly empty image filesystem.
2. `COPY --from=build --chown=10001:10001 /out/server /server` copies **a single executable**, setting numeric ownership.
3. `USER 10001:10001` runs the process under a non-root UID/GID.
4. `HEALTHCHECK ... CMD ["/server", "healthcheck"]` invokes the binary itself in probe mode; independent of shell/curl.
5. `ENTRYPOINT ["/server"]` uses **exec form**, allowing the process to receive signals directly and invoke graceful shutdown logic.

In the runtime output there is **no** `/usr/local/go`, `/src/main.go`, or `/bin/sh` from the builder stage. That is expected because only `/out/server` was copied. However, the binary embeds the needed Go standard library/linked code; **do not assume every vulnerability or risky component has vanished**.

### 5.3. Watch paths in `COPY --from`

`COPY --from=build /out/server /server` reads the source from the `build` stage's filesystem, **not from the host build context**. If the builder outputs the binary to `/app/server` while the runtime stage tries to copy from `/out/server`, the build fails because the file does not exist in the source stage.

Using clear output paths avoids this mistake. A good practice is to **avoid vague globs** like `COPY --from=build /out/* /` when a build produces multiple artifacts; copy only files truly required at runtime.

### 5.4. Why isn't `RUN apk add ...` needed in runtime?

`scratch` has no shell, package manager, or libc. The lab Go app was built with `CGO_ENABLED=0`, so the executable requires no libc loader in this form.

If a real application uses native CGO libraries, external subprocesses, dynamic TLS libraries, Chromium, font renderers, or timezone/CA files, using `scratch` **can break runtime**. In that case, pick a base with the required dependencies or copy vetted runtime files (never the whole toolchain). See sections 9–10.

## 6. Build the Multi-Stage Image and Verify Behavior

### 6.1. Build with Buildx

```bash
# Run from the directory containing main.go and Dockerfile.multi.
docker buildx version

docker buildx build \
  -f Dockerfile.multi \
  -t e2e-msb:multi \
  --load \
  .
```

`--load` loads the single-platform output into the current Engine's Docker image store so `docker run` can use it in the lab. With different Buildx builders/drivers, export behavior varies; if a runner does not support local load, select a compatible builder or exporter instead of assuming the build command automatically pushed to a registry.

This lab does not specify `--platform`, so it expects to build for the default platform of your active builder/Engine. **Verify the platform before running** if the machine is multi-arch or Buildx uses a remote builder.

### 6.2. Observe size and layers

```bash
docker image inspect e2e-msb:multi \
  --format 'ID={{.Id}} SizeBytes={{.Size}} User={{.Config.User}}'

docker history e2e-msb:multi

docker image ls --filter reference='e2e-msb:*'
```

You should observe:

- Runtime image size drops significantly in most cases because the Go SDK and Alpine filesystem are absent.
- Multi-stage image history reflects only components belonging to the exported runtime image, not all build-stage commands as runtime layers.
- Build cache and base images may still reside on the Docker/BuildKit host, because image outputs and local cache have separate lifecycles.

**Do not claim "reduced by exactly 90%" before measuring.** Actual results depend on binary, architecture, flags, base image versions, and build engine.

### 6.3. Run the new image on the exact old port

```bash
# Only when the single container has stopped and the name is free.
docker run --rm -d \
  --name e2e-msb-multi \
  -p 127.0.0.1:18084:8080 \
  e2e-msb:multi

curl -fsS http://127.0.0.1:18084/
curl -fsS http://127.0.0.1:18084/live
curl -fsS http://127.0.0.1:18084/ready

docker ps --filter name=e2e-msb-multi
docker logs e2e-msb-multi
```

HTTP results must **match the baseline**:

```text
hello from multi-stage lab
live
ready
```

If `curl` runs too early before the server opens the port, an initial request may be refused. Use a bounded retry with a deadline to verify startup instead of treating a timing race as an architectural failure. Never retry infinitely and never discard logs on failure.

### 6.4. Verify healthcheck actually runs inside scratch

```bash
docker inspect e2e-msb-multi \
  --format 'Status={{.State.Status}} Health={{.State.Health.Status}}'

docker exec e2e-msb-multi /server healthcheck
```

`docker exec ... /server healthcheck` spawns a small process inside the container, queries loopback `/ready`, and exits with the corresponding code. Neither `sh` nor `curl` is needed inside the image.

If the output shows `Health=starting`, check `start_period`, `interval`, `timeout`, and `retries`, and wait for a probe cycle. If `unhealthy`, inspect the health log output and application before blindly increasing timeouts.

### 6.5. Verify shell is absent — this is the expected result

```bash
# INTENTIONALLY FAILING TEST; do not use as a healthcheck.
docker exec e2e-msb-multi /bin/sh
```

Expect an error reporting `/bin/sh` not found or unable to start the process. This is an **expected property of the scratch runtime**, not proof the app is broken. The `docker exec e2e-msb-multi /server healthcheck` command above is the intended diagnostic path.

For deeper debugging, use logs, `docker inspect`, metrics, external container tools, or a dedicated debug image/stage **in authorized environments**. Never install a shell into a production scratch image just to satisfy a `docker exec sh` habit.

### 6.6. Clean stop and verify process privileges

```bash
docker inspect e2e-msb-multi \
  --format 'User={{.Config.User}} ReadonlyRootFS={{.HostConfig.ReadonlyRootfs}}'

docker stop --time 10 e2e-msb-multi
```

`User=10001:10001` indicates Docker configured the numeric user, though verifying full security boundaries also requires checking capabilities, mounts, read-only rootfs, and runtime policies. `ReadonlyRootFS=false` by default **is not a lab bug**, because the example did not pass `--read-only`; an empty `scratch` image does not automatically make the root filesystem mounted read-only.

The Go app listens for `SIGTERM` and invokes `Shutdown`, giving `docker stop` a chance to terminate gracefully. Exceeding `stop timeout` causes Docker to force-kill the process; production needs its own state-flush plan.

## 7. Evidence-Based Comparison: Before and After Conversion

### 7.1. Suggested observation table

| Criterion | Single-stage | Multi-stage | Significance |
|---|---|---|---|
| Dockerfile | `Dockerfile.single` | `Dockerfile.multi` | Whether builder and runtime are separated |
| Runtime base | `golang:1.26-alpine` | `scratch` | Whether toolchain and Alpine are included |
| Source in runtime image | Has `/app/main.go` | No `/src/main.go` | Fewer unnecessary files |
| Compiler/toolchain | Present from Go base | Not copied from builder | Smaller runtime footprint |
| Executable | `/app/server` | `/server` | Different path, identical behavior |
| Runtime UID/GID | `10001:10001` | `10001:10001` | Privilege invariant |
| HTTP `/ready` | 200 | 200 | Readiness invariant |
| Healthcheck | Binary probe | Binary probe | Independent of shell/curl |
| Host port | `127.0.0.1:18084` | Same | Preserves API exposure |
| Image size | Measured via `docker image inspect` | Measured via same command | No guessed numbers |
| Shell available | Typically `/bin/sh` from Alpine | No shell | Debugging strategy changes |
| Build cache on runner | Present | May still exist | Do not confuse cache with final image |

### 7.2. Commands to collect metrics

```bash
docker image inspect e2e-msb:single \
  --format 'single bytes={{.Size}} layers={{len .RootFS.Layers}}'

docker image inspect e2e-msb:multi \
  --format 'multi  bytes={{.Size}} layers={{len .RootFS.Layers}}'

docker image inspect e2e-msb:single \
  --format 'user={{.Config.User}} entry={{json .Config.Entrypoint}}'

docker image inspect e2e-msb:multi \
  --format 'user={{.Config.User}} entry={{json .Config.Entrypoint}}'
```

`.Size` reports the daemon's image size, **not the exact disk bytes freed** if you delete one tag, because layers can be shared. `docker history` and image metadata are also not full vulnerability scanners.

### 7.3. Calculating percentage change without fake rounding

To compare:

\[
\text{Reduction (\%)} =
\frac{\text{Size}_{single}-\text{Size}_{multi}}
{\text{Size}_{single}}\times 100
\]

Plug in your real measurements. If a multi-stage image turns out larger in an anomalous case (e.g., copying huge assets by mistake), the formula produces a negative number; treat that as a signal to investigate, not a reason to fudge numbers.

### 7.4. Do not compare image size alone

Beyond disk footprint, check:

- Does the final image still contain secrets, source archives, package caches, or unneeded files?
- Is the image built for the right deployment architecture?
- Are CA certificates, timezone/locale data, and dynamic libraries present if required by the app?
- Did user/capabilities/mounts/network exposure shift unexpectedly?
- Does the app start, shut down, log, and pass healthchecks properly?
- Did runtime dependency vulnerabilities drop, or only the OS package count?
- Are image artifacts tied to the tested source commit/digest?

A tiny runtime image that loses TLS connectivity, fails to shut down cleanly, or lacks required data **is not a successful optimization**.

## 8. Accurate Explanation of Image Layers and Build Cache

### 8.1. Why deleting in the same stage may not reclaim old data

Example:

```dockerfile
FROM alpine:3.20
COPY large-build-artifact.tar /tmp/large-build-artifact.tar
RUN rm /tmp/large-build-artifact.tar
```

Once a file is written into a layer by `COPY`, an `rm` in a later layer creates a logical filesystem deletion without necessarily stripping bytes from the earlier layer in image distribution.

This is not a guide to creating real images with that file; the example merely illustrates layer mechanics. In particular, **never copy a secret and delete it later**: the data can persist in layers, build cache, or provenance metadata.

### 8.2. Multi-stage separates the artifact boundary

With:

```dockerfile
FROM golang:1.26-alpine AS build
# Create /out/server in builder...

FROM scratch
COPY --from=build /out/server /server
```

Layers holding the Go toolchain/source in the builder stage are not referenced as runtime layers in the final image. Only the file copied via `COPY --from` contributes to the runtime content.

**However:** the builder cache on a CI runner can still store build sources/intermediate state. When a pipeline handles secrets, use BuildKit secret mounts/proper credential handling along with dedicated GC/retention policies. Never assume multi-stage automatically stops all leaks.

### 8.3. `docker history` and `docker system df` answer different questions

```bash
docker history e2e-msb:multi
docker system df
```

`docker history` inspects the layers/history composed into an image. `docker system df` provides an overview of object disk usage on the Engine. A tiny post-multi-stage image **can coexist with a huge build cache**, especially on long-lived runners. Never run `docker system prune -a --volumes` on a shared CI host just to "prove optimization."

### 8.4. Does multi-stage always build faster?

Not always. Multi-stage primarily **separates concerns and shrinks runtime footprint**, whereas build speed depends on caching, dependency downloads, Dockerfile ordering, BuildKit, remote cache, and hardware.

- With valid cache, steps can be reused across builds.
- With a cold cache, build time includes fetching compilers/base images.
- In multi-platform builds, cross-compilation or emulation changes build times.
- `scratch` makes runtime lean, but does not inherently speed up Go compilation.

**Measure build times on the same runner under identical conditions** if CI speed is also among your goals.

## 9. Things Commonly Lost When Changing the Runtime Base

A frequent cause of failed migrations is verifying only that the image builds without checking **runtime dependencies**. The new stage may be smaller yet omit files the application quietly relies on.

### 9.1. Dynamic linker and CGO

For dynamically linked binaries, the Linux kernel may require a dynamic loader such as `/lib64/ld-linux-x86-64.so.2` or `libc.so` libraries. Moving that binary into `scratch` without copying the matching linker/libraries causes `ENTRYPOINT` to fail with:

```text
exec /server: no such file or directory
```

What makes this confusing: `/server` **actually exists**, yet the dynamic linker it requires is missing. Inspect binary type and dependencies inside a builder/debug environment instead of jumping to the conclusion that `COPY --from` failed.

In the lab, `CGO_ENABLED=0` and the Go standard library produce a binary needing no libc. However, an app using native SQLite drivers, image processing, FFI, or native crypto may require CGO and a matching runtime base.

**Pick the runtime based on dependencies**; do not force every language into `scratch`.

### 9.2. CA certificates and HTTPS clients

The lab's Go HTTP server only serves HTTP on loopback/port 8080; it makes no outbound HTTPS requests. If a real app makes outbound calls to `https://api.example.com` or private registries/services, `scratch` will lack a CA trust store, producing:

```text
x509: certificate signed by unknown authority
```

One solution when a CA bundle is genuinely needed is adding a reviewed dedicated stage:

```dockerfile
# Illustrative snippet for another Dockerfile; do not directly replace
# the full lab Dockerfile.multi.
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

# ... build stage creating /out/server ...

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=certs /etc/ssl/certs/ca-certificates.crt \
     /etc/ssl/certs/ca-certificates.crt
USER 10001:10001
ENTRYPOINT ["/server"]
```

This is an **integration pattern for apps with outbound HTTPS**; it requires a `build` stage as in section 5 and pull/install permissions. Base images and package versions should be managed/pinned per policy. Never copy a cert from an arbitrary endpoint and blindly trust it: CAs must come from a valid PKI source.

Another option is choosing a runtime base with a maintained CA bundle (an appropriate slim/distroless base). Whichever option you choose, test HTTPS/TLS verification from the real runtime. **Never disable TLS verification** to work around an image missing CAs.

### 9.3. Timezone, locale, and user database

`scratch` lacks `/usr/share/zoneinfo`, locale files, and `/etc/passwd` found in typical distro images.

- Programs needing specific IANA timezones may require `tzdata` or embedding timezone data into the application.
- Operations looking up usernames in `/etc/passwd` can fail when only `USER 10001:10001` is set. Numeric UIDs remain valid to the Linux kernel and Docker runtime.
- Libraries relying on locales, fonts, or certificate stores may need dedicated runtime files.

**Do not "fix" a missing user database by reverting to root**; identify the exact dependencies and design the user/filesystem appropriately.

### 9.4. No shell/curl/package manager for debugging

Moving to `scratch` commonly breaks these habits:

```bash
# ILLUSTRATES commands expected to FAIL in the scratch lab image.
docker exec e2e-msb-multi sh
docker exec e2e-msb-multi curl http://127.0.0.1:8080/ready
```

Controlled alternatives:

1. Build health/probe commands into the app or a tiny dedicated diagnostic subcommand.
2. Observe logs, image metadata, and Docker health history from the host.
3. Attach an approved separate debug container/image sharing the network or namespace **when needed and safe**, instead of adding tools to the default production image.
4. Provide runbooks so on-call engineers distinguish "no shell present" from "app crashed."

Trimming runtime tools is an **operational trade-off**, not just a security score.

### 9.5. File permissions and writable paths

When copying the binary to `scratch` with `--chown=10001:10001`, the process can read and execute the binary. However, applications that write log files, create uploads/caches in `/tmp`, or write certificates can fail because those directories do not exist or lack write permissions.

Good principles:

- Log to stdout/stderr for collection by the Docker logging driver/collector.
- Create/mount volumes or tmpfs with proper ownership for writable paths.
- Avoid writing to the root filesystem when the design supports `read_only`.
- Test actual runtime UID/GID permissions, not just the Dockerfile `USER` line.

The lab writes no files, keeping runtime minimal. If you extend the app, add corresponding acceptance tests.

## 10. Not Every Dockerfile Converts with the Same Recipe

The Go lab illustrates a **compiled static executable**. In other stacks, runtime still requires an interpreter/VM or shared libraries.

### 10.1. Node.js

A Node application can compile TypeScript/assets in a builder stage, yet runtime still requires Node.js:

```dockerfile
# ILLUSTRATIVE STRUCTURE; not complete for building an arbitrary project.
FROM node:24-alpine AS build
WORKDIR /app
# Copy lockfile, install dependencies, build...

FROM node:24-alpine AS runtime
WORKDIR /app
# Copy only built output, production dependencies, and needed package metadata.
# Do not copy all dev tools or unneeded source.
```

Do not copy only `dist/` and expect the app to run if it still needs runtime dependencies. Test native libraries on Alpine/musl or choose a base compatible with your packages.

### 10.2. Java

Java can compile and package a JAR using JDK/Maven/Gradle in the build stage, then run on a JRE-only runtime:

```text
Builder stage: JDK + build tool + source
         ↓ produces app.jar
Runtime stage: JRE + app.jar + runtime certs/config
```

`scratch` cannot run a standard `.jar` without a Java runtime. Select a compatible JVM/JRE version, CA/timezone, and memory settings; avoid shipping the full toolchain when runtime needs only the JRE.

### 10.3. Python

Python apps usually require an interpreter, installed runtime wheels/packages, and native libraries. Multi-stage builds can build wheels/virtualenvs in a builder and copy needed artifacts into a compatible Python slim runtime:

```text
Builder stage: Python + compilers + build deps → wheels
Runtime stage: Python interpreter + wheels/runtime deps
```

Copying a virtualenv between two images with mismatched base paths or glibc versions can break; verify Python version, ABI, native dependencies, and paths align.

### 10.4. Static frontends

A frontend building JavaScript assets in a Node builder may need only Nginx/Caddy/an HTTP static server at runtime:

```text
Node build stage: npm ci + npm run build → static assets
Runtime: lightweight web server serving assets
```

However, preserve server configs, MIME types, cache headers, SPA fallback routing, TLS, and user permissions. Image minimalism does not replace HTTP behavior testing.

### 10.5. Runtime base selection checklist

| Question | Go lab scratch | App with interpreter/native deps |
|---|---|---|
| Can the exe run without libc? | Yes, due to `CGO_ENABLED=0` | Must be verified |
| Is a shell/process supervisor needed? | No | App-dependent |
| Is a CA trust store needed? | No for demo app; yes for outbound HTTPS | Usually needed |
| Are timezone/fonts/locale needed? | No in the lab | Potentially needed |
| Need to write files to any paths? | No | Must verify mounts/permissions |
| Can it run non-root? | Yes | Should be designed and tested |
| Can healthcheck run without curl? | Yes, via binary mode | Must prepare a suitable probe |
| How to debug runtime? | Logs, inspect, healthcheck, external debug stage | Runtime-dependent |

**General rule:** the builder holds tools to **create artifacts**; runtime holds **the artifact and all dependencies required to run**—nothing less, and nothing more unless needed.

## 11. Multi-Stage and BuildKit Caching: Optimizing Further Without Breaking Output

### 11.1. Optimizing `COPY`/dependency ordering

Because the lab has only `main.go`, the Dockerfile is simple. For real Go apps with `go.mod`/`go.sum`, you can leverage cache:

```dockerfile
# Snippet for real Go module projects; do not run with a main.go-only lab.
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

When only source code changes while `go.mod`/`go.sum` stay constant, the module download step can reuse cache. In production, pin module versions, verify checksums, configure trusted proxies, and control build contexts.

### 11.2. BuildKit cache mounts

With a compatible BuildKit frontend:

```dockerfile
# Conceptual example for Go modules; requires go.mod/go.sum and module cache.
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

Cache mounts can cut build times, yet **do not belong to the runtime output** unless copied into the artifact. They should not be used to store secrets or act as the sole source of correctness.

If the builder runs on a shared runner, never run `docker builder prune -a` in every job. Maintain cache/quota/TTL governance policies so one pipeline does not wipe another's cache.

### 11.3. `--no-cache` is not a deployment strategy

`docker build --no-cache` is useful to test certain caching hypotheses, but it does not fix:

- Wrong source/Docker build context.
- Mutating base image tags.
- Unpinned dependencies.
- Missing CA bundles or dynamic linkers in runtime.
- Failing to recreate containers after image/config changes.

Best practice is fixing cache inputs properly, not permanently disabling cache out of suspicion.

### 11.4. Build reproducibility differs from small runtime images

A multi-stage image can be tiny yet remain non-reproducible if:

- Base images use mutable tags.
- `go build` fetches unpinned modules.
- Build tools/metadata/timestamps vary.
- The CI runner injects untracked files not in Git.
- Toolchain versions or target platforms differ.

At release time, use a fixed commit SHA, approved base digests, lockfiles, and a controlled Buildx builder version; record the registry manifest/index digest after push. A small image does not prove source provenance or valid signatures.

## 12. Extension: Multi-Platform Builds for `linux/amd64` and `linux/arm64`

Multi-stage and multi-platform are **two distinct concepts**:

- Multi-stage: separates **builder/runtime roles** inside a Dockerfile.
- Multi-platform: produces image manifests for **multiple OS/CPU architectures**, commonly distributed via an OCI image index.

The lab Dockerfile uses `FROM --platform=$BUILDPLATFORM` and `ARG TARGETOS TARGETARCH` so pure Go applications can cross-compile from the builder's architecture to the target architecture.

### 12.1. Why is `--platform=$BUILDPLATFORM` helpful?

Suppose the builder runs `linux/amd64` while needing `linux/arm64` output:

```text
BUILDPLATFORM = linux/amd64   → runs amd64 Go compiler
TARGETPLATFORM = linux/arm64  → compiles GOARCH=arm64 binary
```

Placing the compiler stage on the target ARM64 platform could force an AMD64 builder without native ARM hardware to run the compiler through QEMU emulation, slowing or breaking builds. With **pure Go + CGO disabled**, cross-compiling avoids executing the compiler under emulation. Still, emulation or native runners may be needed for tests or other build commands.

### 12.2. Inspecting the active builder

```bash
docker buildx ls
docker buildx inspect
```

These are read-only inspection commands. Builder drivers/configs dictate supported platforms and exporters. Do not create/delete shared builders merely to run an example.

### 12.3. Build for a single platform and test

If your host runs AMD64 and the builder supports it:

```bash
docker buildx build \
  --platform linux/amd64 \
  -f Dockerfile.multi \
  -t e2e-msb:amd64 \
  --load \
  .
```

You can then run tests on an AMD64 host. If your machine is ARM64, requesting `linux/amd64` may load successfully yet **is not guaranteed to execute** if runtime lacks binary emulation. Always test on real target architectures or properly configured compatible environments.

### 12.4. Publishing multiple platforms via a registry

In a pipeline **authorized to push** with valid `IMAGE_REPO` and `RELEASE_TAG` variables:

```bash
# TEMPLATE for CI release; do not run literally without credentials.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -f Dockerfile.multi \
  --tag "$IMAGE_REPO:$RELEASE_TAG" \
  --provenance=mode=min \
  --push \
  .

docker buildx imagetools inspect "$IMAGE_REPO:$RELEASE_TAG"
```

Multi-platform builds typically use `--push` to export the manifest/index to a registry. `--load` into the classic Docker image store has limitations with multi-platform outputs; some image stores support multiple platforms, so check your actual Engine/driver instead of assuming uniform handling.

After pushing, record the **index digest or manifest digest appropriate for the release target**. If deployment uses `repo@sha256:digest`, that must be the real descriptor in the target registry, not `docker image inspect .Id` of a local image config.

### 12.5. Build success does not replace per-platform testing

| Result | What it proves | What it does not prove |
|---|---|---|
| Buildx exports two manifests successfully | Outputs exist for both target platforms | App runs correctly on both |
| `imagetools inspect` shows amd64/arm64 | Registry index holds matching descriptors | Runtime dependencies are complete |
| Smoke test passes on amd64 | amd64 artifact runs in test environment | arm64 artifact also passes |
| Smoke test passes on arm64 | arm64 artifact runs in test environment | Production behavior under load is sufficient |

When using native CGO libraries or non-pure-Go cross-builds, you need matching toolchains and sysroots for the target architecture. `GOOS`/`GOARCH` only solves part of the problem.

## 13. Integrating the Multi-Stage Version into Docker Compose

If a project already deploys via Compose, you can specify the runtime stage in Dockerfile build settings.

### 13.1. Optional `compose.lab.yaml` file

You can create the following additional file **in the lab directory** (not required to complete sections 4–7):

```yaml
name: e2e-msb-lab

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.multi
      target: runtime
    image: e2e-msb:compose
    ports:
      - "127.0.0.1:18084:8080"
    restart: "no"
```

`target: runtime` is the stage name `AS runtime`, not a file path. Docker Compose passes build settings to the supported builder. If the project uses env variables, build args, or overrides, inspect the merged config before applying.

### 13.2. Test Compose without colliding with previous containers

Only run after stopping `e2e-msb-single` and `e2e-msb-multi` to free the host port:

```bash
docker compose -f compose.lab.yaml config
docker compose -f compose.lab.yaml up -d --build
docker compose -f compose.lab.yaml ps -a

curl -fsS http://127.0.0.1:18084/ready
docker compose -f compose.lab.yaml logs --tail=30 api
```

Check Docker health once probes run long enough. If your Compose version supports `--wait`, you can use a bounded readiness wait; still, **healthchecks do not replace end-to-end business tests**.

### 13.3. Clean up the exact Compose project after the lab

```bash
docker compose -f compose.lab.yaml down
```

This lab uses no volumes. Do not run `down -v` or `docker system prune` "just to be clean": those commands have broader scope and may remove resources belonging to other workflows.

Do not reuse `e2e-msb-lab` if another project on the Engine already uses that name; in CI, use unique project names per job attempt. Built tags may validly remain in cache after `down`.

### 13.4. Compose `restart` differs from rebuilding/recreating the image

After editing a Dockerfile:

- `docker compose restart` only restarts existing containers; **it does not rebuild the image or ensure a new container is created**.
- `docker compose up -d --build` builds per current config and applies changes that can trigger recreation.
- Operators still must verify **container/image IDs and behavior** after rollout.

A correctly written multi-stage Dockerfile does nothing if production containers are still running the old single-stage image—the migration **has not taken effect yet**.

## 14. CI/CD: Build the Right Target, Test the Right Artifact, Export the Right Image

### 14.1. Recommended workflow

```mermaid
flowchart TD
    A["Checkout approved source commit"] --> B["Validate source + Dockerfile"]
    B --> C["Build multi-stage target runtime"]
    C --> D["Static/runtime security checks"]
    D --> E["Test container health and HTTP contract"]
    E --> F{"PASS?"}
    F -->|"No"| G["Save logs/evidence, fail pipeline"]
    F -->|"Yes"| H["Push exact artifact / index"]
    H --> I["Record digest, SBOM/provenance"]
    I --> J["Verify source, signature, and digest"]
    J --> K["Deploy image@sha256"]
    K --> L["Smoke test, health, and monitor"]
    L --> M["Keep rollback digest"]
```

The crucial rule is **never claim "image X was tested" if the pipeline builds a separate artifact Y to push without verifying it**. Rebuilding in a different job can yield different bytes due to base tags, toolchains, dependencies, or time.

### 14.2. CI smoke test sample using a job-scoped container

This is a Bash/Buildx example for a lab runner, **requiring no host port publishing**. CI provides a numeric `CI_JOB_ID` and a `CI_RUN_ATTEMPT`; on shared Engines, the platform must guarantee unique container names across that scope.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI job ID required}"
: "${CI_RUN_ATTEMPT:=1}"
[[ "$CI_JOB_ID" =~ ^[0-9]+$ ]] || exit 2
[[ "$CI_RUN_ATTEMPT" =~ ^[0-9]+$ ]] || exit 2

NAME="e2e-msb-ci-${CI_JOB_ID}-${CI_RUN_ATTEMPT}"
IMAGE="e2e-msb:ci-${CI_JOB_ID}-${CI_RUN_ATTEMPT}"
CID=""

cleanup() {
  original_rc=$?
  trap - EXIT
  if [ -n "$CID" ]; then
    docker rm -f "$CID" >/dev/null 2>&1 || {
      echo "Cleanup failed for $CID" >&2
      if [ "$original_rc" -eq 0 ]; then
        original_rc=70
      fi
    }
  fi
  exit "$original_rc"
}
trap cleanup EXIT

# This build targets one platform to load and test locally.
docker buildx build \
  -f Dockerfile.multi \
  --target runtime \
  -t "$IMAGE" \
  --load \
  .

# Do not delete colliding containers: if the name exists, create must fail.
CID=$(docker run -d \
  --name "$NAME" \
  --label "com.example.ci.job-id=$CI_JOB_ID" \
  "$IMAGE")

ready=0
for ((attempt=1; attempt<=20; attempt++)); do
  if docker exec "$CID" /server healthcheck >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done

if [ "$ready" -ne 1 ]; then
  docker logs "$CID" >&2 || true
  echo "Readiness timeout" >&2
  exit 1
fi

docker inspect "$CID" \
  --format 'User={{.Config.User}} Status={{.State.Status}}'
echo "Multi-stage runtime smoke test passed"
```

**Script notes:**

- Names/labels only help organize resources; they are not security boundaries between jobs with Docker API access—prefer isolated runners for untrusted code.
- `CID` is assigned only after `docker run` succeeds. On a name collision, `create` fails and `cleanup` **does not delete someone else's container**.
- Cleanup preserves test exit codes; if tests pass yet container removal fails, it returns a non-zero code so CI does not silently succeed.
- Uses bounded retries for readiness instead of guessing with a single `sleep`.
- The smoke test calls `/ready` from **inside the container** via the binary healthcheck, which does not exercise host publishing/ingress. Real CI needs additional integration tests over the real network path.
- Local image tags and builder cache may remain on the runner after the job; let platform GC policies manage them rather than pruning shared caches in cleanup hooks.
- For CI providers without numeric IDs, adopt another unique naming scheme instead of a fixed name.

### 14.3. Verifying release identity

In release pipelines, multi-stage images should be linked to a **verified source commit** and OCI digest. For example:

```text
Source commit: <full Git SHA>
Dockerfile: Dockerfile.multi, target runtime
Build platform: linux/amd64, linux/arm64
Runtime base: scratch (+ explicit runtime dependencies)
Registry artifact: repo@sha256:<digest>
Tests: HTTP/health, non-root, platform, resource/security
```

Recording a tag like `app:latest` does not prove which artifact was tested. When using Buildx `--provenance` or SBOM, verify attestation subject digests and builder/source identities against release policy; **generating metadata is not the same as verifying metadata**.

### 14.4. Scan both the runtime image and the build chain

Multi-stage reduces packages/tools in the final image, so runtime image scanners may report fewer dependencies. However:

- The builder base/toolchain remains a **build-chain dependency** requiring updates/control.
- Go binaries can embed libraries/modules that do not show up as OS packages.
- Vulnerability scanners vary in coverage and false negatives.
- Source, SBOM, provenance, signatures, and CI permissions remain critical.
- Fewer scanner-reported CVEs does not eliminate all risk or guarantee compliance.

A strong security gate checks **the runtime artifact** while also governing **builders/sources/dependencies**, rather than merely counting packages.

### 14.5. Rollout and rollback

Suppose a single-stage image is already running in production:

```text
Old release: source commit S → runtime digest D1 (single-stage)
New release: source commit S → runtime digest D2 (multi-stage)
```

Migrations can hold the source commit `S` constant to minimize variables changed. If behavior diverges, investigate runtime packaging, dependencies, or config first rather than simultaneously guessing about new source code bugs.

Before deploying D2, keep D1 and prepare rollback to **the exact digest D1**, not a mutable tag. If database/schema/volume/config changes exist, evaluate compatibility separately; rolling back an image does not roll back data.

## 15. Troubleshooting When Migrating Single-Stage to Multi-Stage

Not every post-migration failure is caused by `scratch`. Separate **build**, **image export**, **container startup**, and **runtime request** errors to fix the right layer.

| Symptom | Possible cause | Check and remediation |
|---|---|---|
| `failed to calculate checksum` or `COPY main.go: not found` | Wrong build context, missing file, or excluded by `.dockerignore` | Check trailing `.` on build command, filenames, and actual context |
| `COPY --from=build ... not found` | Builder wrote binary elsewhere, or stage failed to produce it | Match `-o /out/server` with `COPY --from=build /out/server` |
| `RUN go build` says missing `go.mod`/package | Build command assumes a module/package that isn't present | Lab builds `/src/main.go` directly; real projects need `go.mod` and deps |
| Build ignores `BUILDPLATFORM`/`TARGETARCH` | Legacy builder or out-of-scope args in Dockerfile | Use compatible BuildKit/Buildx; declare `ARG TARGETOS TARGETARCH` in stage |
| Wrong `GOOS`/`GOARCH` | Target platform not set/passed properly | Check `docker buildx inspect` and build `--platform` |
| `exec /server: no such file or directory` even though binary copied | Missing dynamic loader or runtime dep, or wrong binary path | Check file target, static/dynamic linking, interpreter, and architecture |
| `exec format error` | Binary compiled for wrong OS/CPU | Build matching `TARGETOS/TARGETARCH`; check manifest and node architecture |
| `permission denied` running `/server` | Wrong executable mode, mount option, or permissions | Check artifact mode, COPY/USER, mount policy; do not use root to mask it |
| Container stops immediately | Wrong entrypoint/args, startup crash | Check `docker logs`, `docker inspect .State`, test binary from build/debug stage |
| `docker exec ... sh` fails | `scratch` has no shell | Expected behavior; use `/server healthcheck` and logs |
| Healthcheck `unhealthy` | Probe failing, wrong timing, or app not ready | Inspect Docker `Health.Log`, HTTP status, startup timing |
| Host `curl` refused yet container healthy | Wrong published port, remote Docker context, firewall/port conflict | Check `docker port`, Engine host, and network path |
| Outbound HTTPS fails `x509 unknown authority` | `scratch` lacks CA bundle or CA is untrusted | Add vetted CA bundle or use a base with CAs; never disable TLS |
| Local timezone fails | Runtime lacks zoneinfo data | Use UTC or supply `tzdata`/embedded zone database |
| CGO app crashes/fails to start | Native libs/loader absent in `scratch` | Choose compatible runtime base or copy exact native runtime deps |
| Writes to `/tmp`/`/data` denied | Missing directory or insufficient UID/GID permissions | Configure tmpfs/volumes and ownership properly |
| `docker buildx build --load` multi-platform fails | Exporter/image store doesn't support multi-platform load | Use registry exporter `--push` or a compatible store; test platforms individually |
| Multi-stage image is not smaller | Accidentally copied source/deps, huge runtime base, or wrong target | Check `docker history`, `inspect .Size`, `--target`, and COPY paths |
| `docker system df` stays large despite tiny runtime image | Builder cache/base layers remain on Engine | Distinguish runtime distribution size from host cache; GC per policy |
| `docker compose up` still runs old image | Didn't rebuild/recreate service or wrong context | Check `docker compose config`, `up -d --build`, inspect container image |
| Base image pull fails | Auth, registry, DNS, proxy, TLS/rate limit | Fix pull path at builder/Engine; never enable insecure registry |
| CI green yet production fails | Tested only one platform/path, different runtime config | Smoke-test artifact by digest/target architecture and monitor post-deploy |

### 15.1. Investigation flowchart

```mermaid
flowchart TD
    A["Multi-stage image fails checks"] --> B{"Did build stage succeed?"}
    B -->|"No"| C["Context, COPY, Go args, dependencies"]
    B -->|"Yes"| D{"Was runtime image exported properly?"}
    D -->|"No"| E["--target, --load/--push, manifest"]
    D -->|"Yes"| F{"Does container start?"}
    F -->|"No"| G["Binary path, exec format, dynamic loader, permissions"]
    F -->|"Yes"| H{"Are health and HTTP accurate?"}
    H -->|"No"| I["Logs, probe, runtime files, network"]
    H -->|"Yes"| J{"Are security/data/size invariants met?"}
    J -->|"No"| K["Inspect image, UID, mounts, deps, scan"]
    J -->|"Yes"| L["Test platforms, record digest, and release safely"]
```

### 15.2. Useful state-reading commands

```bash
docker image inspect e2e-msb:multi
docker history e2e-msb:multi

# Only when the lab container exists.
docker logs e2e-msb-multi
docker inspect e2e-msb-multi \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Health={{json .State.Health}}'

docker buildx ls
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

`docker inspect` in real systems may expose sensitive env variables or mount paths. **Never paste raw output into public tickets**; select only needed fields and redact secrets.

### 15.3. When an unexpected `no such file or directory` happens

Do not rush to edit `COPY` if the Dockerfile already copies the right file. Follow this order:

1. Verify the container actually runs `e2e-msb:multi` with the expected ID/digest.
2. Verify `ENTRYPOINT` points to a path existing in the built runtime stage.
3. Inspect the binary's target OS/CPU and executable type in a **builder/debug environment**, without relying on a shell inside `scratch`.
4. Check dynamic interpreter and shared libraries if not a pure Go static binary.
5. If it fails only on ARM64/AMD64, cross-check manifest/index and runtime architecture.

In the lab's Go app, `CGO_ENABLED=0` makes missing-libc unlikely; still verify paths, architecture, or image output with evidence.

### 15.4. When runtime lacks TLS certificates

If x509 errors appear only after moving to `scratch`, compare:

- Where was the CA bundle in the old image?
- Does the new image have a CA bundle and can Go runtime read it?
- Does the target service URL/hostname have a valid SAN/chain?
- Is there a private CA or corporate TLS inspection needing official trust?

Only after verifying the certificate chain should you add the valid CA or pick an appropriate runtime base. Never use `curl -k` or skip TLS verification to "prove the image runs."

## 16. Security: Multi-Stage Shrinks Footprint, Not a Universal Patch

### 16.1. Risk surfaces reduced in the lab

The multi-stage image no longer carries:

- Go compiler/SDK from the builder.
- `main.go` source in the runtime filesystem.
- Alpine shell/package manager from the builder.
- Build-related tools and packages unnecessary for the application.

This can reduce runtime components needing maintenance and eliminate certain attack vectors. However, it **does not make all CVEs vanish** and does not replace vulnerability scanning or runtime hardening.

### 16.2. Remaining risks

| Layer | Examples of remaining risk | Controls |
|---|---|---|
| Source code | Logic bugs, SSRF, injection | Tests, review, scanning, application controls |
| Go binary | Vulnerabilities in linked stdlib/dependencies | Upgrade toolchain, SBOM, rebuild |
| Runtime permissions | Overly broad caps/mounts granted to container | USER, cap drop, read-only FS, mount restrictions |
| Network | Unintentionally exposed endpoints | Loopback bind in lab, firewall/ingress policies |
| Supply chain | Compromised base image/builder/repository | Pin digest, provenance, signatures, CI identity |
| Build secrets | Credentials leaked into image or cache | BuildKit secret mounts; no ARG/COPY secrets |
| Data | Wrong volume/bind permissions, data loss on recreate | Backups, identity, mount policy, lifecycle tests |
| Availability | Slow startup, failing healthchecks, memory/resource limits | Readiness, resource tests, observability, rollback |

### 16.3. Numeric non-root user is one layer, not full defense

`USER 10001:10001` reduces default process privileges inside the Linux container. However:

- Host UIDs and user namespaces/rootless mode have distinct semantics for bind mounts.
- Docker runtime still needs capability drops and restrictions on sensitive mounts.
- Running with `--privileged` or mounting the Docker socket **bypasses non-root protections on the host**.
- `/etc/passwd` is not required by the Linux kernel for numeric UIDs, though some libraries/apps expect a user database.

In production, evaluate `read_only`, `cap_drop`, `security_opt`, seccomp/AppArmor/SELinux, and environment network policies; never apply flags blindly without workload testing.

### 16.4. Why not pass secrets in build ARG?

`ARG` and certain build metadata/history/provenance can expose values unsuitable for long-term storage. Never write:

```dockerfile
# ANTI-PATTERN: illustrative only; never use in a real Dockerfile.
ARG GITHUB_TOKEN
RUN echo "$GITHUB_TOKEN"
```

If the builder needs to fetch private modules, use BuildKit secret mounts or SSH forwarding per documentation/policy with minimal scope; ensure build steps never write secrets into output artifacts, logs, or persistent caches.

### 16.5. Scanning runtime and builder for two different purposes

- **Runtime image scan:** components shipped in the distributed image.
- **Source/dependency/toolchain assessment:** builder image, Go compiler, modules, source code, and CI behavior.
- **Provenance/SBOM:** data tracing which sources/materials built the image, per toolchain support and trust policy.
- **Runtime validation:** application behavior, health, resource limits, and security invariants.

A runtime image empty of OS packages does not excuse scanners from inspecting libraries compiled into the binary.

## 17. Migration Runbook for a Real Service

In production, avoid changing source code, base image, database schema, ports, user, and build strategy simultaneously unless necessary. Aim to **minimize changed variables** so the impact of multi-stage can be proven.

### 17.1. Phase 0 — Lock baseline and authorization

Record:

- Source commit and current single-stage Dockerfile.
- Current registry image digest, platform, base image, and release ID.
- Baseline image size, history, and vulnerability scan.
- Container runtime config: user, ports, volumes, env, healthcheck, and resource limits.
- Smoke/integration test behavior, latency/resource metrics, and error rates.
- Deploy/rollback procedures, data compatibility, and change window.

Never use the mutable `latest` tag as the sole identifier of an old release.

### 17.2. Phase 1 — Separate builder from runtime

1. Name the builder stage clearly, e.g., `AS build`.
2. Keep build commands/inputs aligned with the approved source commit.
3. Specify an explicit artifact output path, e.g., `/out/server`.
4. Add a runtime stage matching the app type: scratch, distroless, or slim.
5. `COPY --from` only the required runtime binaries/assets/configs.
6. Set appropriate user, permissions, entrypoint/command, and healthcheck.
7. Exclude source, compilers, tokens, or build cache unless needed at runtime.

### 17.3. Phase 2 — Build and test in an isolated environment

- Build both single-stage and multi-stage from **the same source revision** whenever possible.
- Compare HTTP responses, startup/shutdown, healthchecks, and logs.
- Test relevant data/volumes, network/TLS, timezone/locale, and native libraries.
- Run tests on the exact target CPU architectures to be deployed.
- Measure image size, startup latency, and runtime resources in comparable environments.
- Scan the runtime image and assess builder/toolchain/dependencies.

Never push an untested image to production merely because it shrank.

### 17.4. Phase 3 — Publish and verify the artifact

Once checks pass:

1. Build/push the runtime target only; never publish the builder stage as a production image.
2. Record the registry manifest/index digest **after push**.
3. Attach source commit, builder metadata, SBOM/provenance per policy.
4. Verify signer/subject digest/source identity if required by release gates.
5. Test/pull the artifact by digest rather than relying solely on tags.
6. Retain the prior single-stage artifact as a rollback candidate where appropriate.

### 17.5. Phase 4 — Rollout, monitor, and rollback

Deploy to canary/staging first if supported. After deploy:

- Confirm containers run the expected digest and architecture.
- Verify readiness and live request paths (host/container/ingress).
- Verify job processing, data integrity, outbound TLS, and volume permissions.
- Monitor errors, resource usage, and stop/restart behavior over an appropriate window.
- On failure, roll back by the old digest and follow runbooks accounting for data/schema compatibility.

**Migration exit criterion:** behavior is preserved or improved as required, no runtime dependencies are missing, security invariants hold, and the new release is traceable/rollback-ready. Smaller size is only **one** of the criteria.

## 18. Extension Exercises to Self-Test Skills

The exercises below apply to a **dedicated lab environment**. Never run intentional fault-injection steps on user-facing environments.

### 18.1. Exercise A — Prove source exists only in the builder

Tasks:

1. Build `e2e-msb:single` and `e2e-msb:multi`.
2. Record image IDs/sizes and layer counts.
3. Inspect the Dockerfiles to verify `main.go` is copied only into the `build` stage of the multi-stage version.
4. Run both containers and verify identical HTTP responses.
5. Run `docker exec ... /bin/sh` on the scratch image, **recording the expected error** rather than treating it as a failed migration.

**Expected answer:** the multi-stage image copies only the binary from the builder; toolchain/source are not files in the final runtime stage. A shell inside `scratch` is unnecessary to prove the app works.

### 18.2. Exercise B — Intentionally break the `COPY --from` path

In a **lab-only** copy of the Dockerfile, replace:

```dockerfile
COPY --from=build /out/server /server
```

with:

```dockerfile
# INTENTIONALLY WRONG: builder does not create /out/wrong-server.
COPY --from=build /out/wrong-server /server
```

Rebuild and observe the error. Answer:

- Does the failure occur at **build time** or runtime?
- Where was the file actually produced?
- Why are explicit output paths between stages important?

**Expected answer:** Docker/BuildKit cannot find the source file in the build stage when executing `COPY --from`, preventing the runtime image from being created. Fix the path; no network, permission, or registry credential changes are needed.

### 18.3. Exercise C — Intentionally break the healthcheck

In a copy of `Dockerfile.multi` on the lab Engine, replace the exec-form healthcheck with a shell form incompatible with `scratch`:

```dockerfile
# INTENTIONALLY WRONG if runtime is scratch without a shell:
HEALTHCHECK CMD wget -q -O- http://127.0.0.1:8080/ready
```

Even if the Dockerfile builds and the container serves HTTP normally, the healthcheck fails because shell/wget are absent. Observe:

```bash
# Run only while the intentionally broken lab container exists.
docker inspect TEN_CONTAINER_LAB \
  --format '{{json .State.Health}}'
```

**Expected answer:** a broken healthcheck does not prove the Go app isn't running. Keep an exec-form probe using the binary itself or provide a compatible probe tool; never delete the healthcheck just to replace `unhealthy` with "unchecked."

### 18.4. Exercise D — Controlled outbound HTTPS

Suppose the service begins calling an organization HTTPS endpoint. Design:

- A CA trust bundle sourced from a trusted authority.
- Complete certificate chain inside the runtime image.
- Testing hostname/SAN, expiry, and TLS handshake from the container runtime.
- No private keys baked into the image.
- No `InsecureSkipVerify` to temporarily silence x509 errors.

Explain why `scratch` lacks CAs by default and weigh **adding a certs stage** versus **a runtime base with CAs**. Do not call a production HTTPS endpoint or send real credentials in this exercise.

### 18.5. Exercise E — Multi-platform image index

Using an authorized lab registry:

1. Build/push `linux/amd64` and `linux/arm64` from `Dockerfile.multi`.
2. Use `docker buildx imagetools inspect` to view platforms.
3. Record actual index digest/manifest descriptors.
4. Run smoke tests on each appropriate platform.
5. Explain why `--load` into a classic image store cannot validate both platforms.

If lacking an ARM64 registry/runner, **do not assume the exercise passed**; document the limitation and complete only authorized inspect/build steps.

### 18.6. Exercise F — Choosing the right runtime for non-Go apps

Consider a Python app using Pillow or a Java service with a JAR. Specify:

- Which compiler/dependency tools the builder stage needs.
- Which interpreter/JVM and shared libraries runtime needs.
- Which artifacts need `COPY --from`.
- How to pin dependencies and check ABI compatibility.
- Additional smoke/health/security tests required.

**Expected answer:** never pick `scratch` merely because it is small; pick a base meeting runtime requirements, then strip unneeded build dependencies.

### 18.7. Exercise G — Proving zero regressions on rollout

Create an evidence table for both versions:

```text
Source revision: same verified commit
Single-stage digest: D1
Multi-stage digest: D2
Target platform: linux/amd64
Test endpoints: /, /live, /ready
Runtime user: 10001:10001
Startup/stop: logs + graceful shutdown
Network/volume/TLS requirements: per real app
Result: PASS / FAIL / NOT TESTED, with timestamp
```

A solid conclusion states **what was tested, in which environment, and remaining limitations**. If you only ran basic HTTP checks, do not claim you verified data persistence or TLS egress when the app does not exercise them.

## 19. Pre-CI/CD Conversion Checklist

### 19.1. Before editing the Dockerfile

1. Identified the exact source commit and old release Dockerfile?
2. Recorded baseline image ID/digest, size, history, and runtime behavior?
3. Understood build context and `.dockerignore` to avoid copying secrets?
4. Separated build-time dependencies from runtime dependencies?
5. Checked whether the app requires CGO/native libraries, JVM/interpreter?
6. Assessed needs for CA bundle, timezone data, locale/fonts, and user database?
7. Recorded current user, ports, healthcheck, ENTRYPOINT/CMD, and stop signals?
8. Have a dedicated lab runner/Engine without affecting other workloads?

### 19.2. During conversion

9. Builder stage is clearly named and uses the right toolchain version?
10. Output artifact uses a deterministic path, e.g., `/out/server`?
11. `COPY --from=build` copies only required runtime binaries/assets?
12. Runtime stage uses a base compatible with the binary/dependencies?
13. `USER` and file modes/ownership fit a non-root process?
14. `ENTRYPOINT` uses exec form and handles signals properly?
15. HEALTHCHECK does not depend on shell/curl if choosing `scratch`?
16. Dockerfile holds no credentials in ARG, COPY, or layers?
17. Builder/build cache are managed separately from the runtime image?
18. Buildx target/platform args are properly scoped to the target architecture?

### 19.3. Verifying results

19. Were both images built from the same source revision (when comparing packaging)?
20. Do HTTP endpoints and error behavior match the contract?
21. Does the healthcheck transition to `healthy` meaningfully?
22. Does the process stop on SIGTERM without zombies or data loss?
23. Are there any native linker, cert, timezone, or file permission errors?
24. Did runtime user/capabilities/mounts/network exposure avoid unintended expansion?
25. Were sizes/layers measured and recorded instead of guessed?
26. Was the runtime artifact scanned and builder/toolchain/dependencies assessed?
27. For multi-platform, were all target architectures tested/inspected?
28. If using Compose, verified containers were recreated with the new image?

### 19.4. Release and operations

29. Are base images and dependencies pinned/updated per policy?
30. Recorded registry digest after push, not confused with local config ID?
31. Linked/verified source commit, SBOM/provenance, and artifact identity per release policy?
32. Deployed the exact tested artifact rather than rebuilding a drifting tag?
33. Post-deploy smoke test run over real ingress/network path?
34. Rollback plan covers old digest, data compatibility, and change window?
35. CI cleanup removes only job-scoped resources, never pruning shared cache/images?
36. Maintained before–after evidence, untested limitations, and responsible owner?

**You do not need a forced "PASS" on irrelevant items**, yet every genuinely required runtime condition must have a matching check. Skipping an item because it is inapplicable differs from leaving an item **untested while risk remains**.

## 20. Self-Test Questions

1. What is the core difference between a multi-stage build and a single-stage build?
2. Why doesn't deleting compiler/source in a later layer necessarily reduce image size as expected?
3. What roles do `FROM ... AS build` and `COPY --from=build` play?
4. Why is naming stages better than copying from stage index `0` in complex Dockerfiles?
5. Is the final stage exported by default? When is `--target` used?
6. Why can the build stage persist in BuildKit cache even when the runtime image lacks a compiler?
7. In the Go lab, why is `CGO_ENABLED=0` used?
8. Does `CGO_ENABLED=0` automatically make a binary compatible with every architecture?
9. Why can't a `scratch` runtime run `docker exec ... /bin/sh`?
10. How does HEALTHCHECK work in the `scratch` lab image?
11. Why doesn't a `200` readiness response in the lab prove a production database is ready?
12. How do `USER 10001:10001` and `--chown=10001:10001` differ in role?
13. Why doesn't `scratch` automatically imply a read-only filesystem?
14. Why can a binary exist yet still report `no such file or directory` at execution?
15. What should you inspect when a container reports `exec format error`?
16. Why can an HTTPS client raise x509 errors after switching from Alpine to `scratch`?
17. Should you use `InsecureSkipVerify` or disable TLS to bypass missing CA errors?
18. Can Java/Python/Node apps use the exact same `scratch` runtime as the Go lab?
19. Why does `docker image inspect .Size` differ from disk space freed when deleting an image tag?
20. Do two builds from the same commit SHA always produce the same image digest? Why or why not?
21. How do `BUILDPLATFORM`, `TARGETOS`, and `TARGETARCH` assist Go cross-builds?
22. How does Buildx multi-platform `--push` differ from `--load` in the classic image store?
23. What does a multi-platform index hold, and why isn't testing amd64 sufficient for arm64?
24. Why isn't `docker compose restart` enough to apply a new Dockerfile?
25. Why verify HTTP behavior and health before comparing image sizes?
26. Does multi-stage automatically make build times faster?
27. Do BuildKit cache mounts automatically become files in the runtime image?
28. Should every CI job run `docker system prune -a --volumes` during cleanup?
29. Why is a source-revision label not a digital signature or proof of origin?
30. If the new image is smaller yet outbound TLS fails, did the migration PASS?
31. In a rollback, why is the old digest more trustworthy than a mutable tag name?
32. What types of evidence should a solid migration record capture?

### Reference hints

- **Q1–6:** Multi-stage uses multiple `FROM` statements and copies only required artifacts into runtime; builder cache has a separate lifecycle. Deleting in a later layer does not erase bytes from earlier layers.
- **Q7–13:** Pure Go with CGO disabled builds binaries with minimal C runtime needs; `scratch` has no shell. Use binary probes and numeric `USER`; read-only rootfs must be configured explicitly.
- **Q14–18:** Dynamic interpreters, architecture, CA/timezone, and runtime VMs/interpreters must be verified; never disable TLS to mask errors.
- **Q19–23:** Image size differs from freed disk; reproducibility depends on many inputs. Cross-platform requires target args, image index, and per-platform tests.
- **Q24–28:** A new Dockerfile requires building/recreating and regression testing. Multi-stage does not automatically speed up builds; caching and cleanup need policies.
- **Q29–32:** Labels are not signatures; migration passes only when behavior and security hold, releases are tracked by digest, and rollback is verified.

## 21. Summary

This practice converted a **single-stage** Go Dockerfile into a **multi-stage build** while keeping the application unchanged:

```text
Before:
  golang base + source + compiler + binary
     └── runtime image still carries toolchain

After:
  Build stage: Go toolchain + source → /out/server
     └── Runtime stage: scratch + /server
           └── non-root + healthcheck + exec-form ENTRYPOINT
```

The main value is not merely a smaller image. Multi-stage builds **draw a clear boundary between build and runtime environments**, cut extraneous files/tools from distributed artifacts, simplify dependency control, and clarify the security surface. In return, minimal runtimes demand exact knowledge of what your app requires: binary ABI, CAs, timezones, user/permissions, networking, healthchecks, and debugging strategies.

A successful migration requires **before-and-after evidence**: build from the right source/target, compare images/layers with real data, verify HTTP/health/shutdown, uphold security/data invariants, test multi-platform images where they will run, and tie releases to rollback-ready digests. This forms the foundation for taking multi-stage techniques from a small Dockerfile exercise into dependable CI/CD pipelines.
