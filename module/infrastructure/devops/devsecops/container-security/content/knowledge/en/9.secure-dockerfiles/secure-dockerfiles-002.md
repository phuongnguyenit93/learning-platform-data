# Multi-stage Builds to Separate Compilation and Execution Environments

> **Chapter:** Secure Dockerfiles  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Designing and verifying multi-stage Dockerfiles, software supply chain, process privileges, and container operational requirements on Docker/Kubernetes.

## Learning Objectives

Upon completing this lesson, learners can:

1. Explain how the **build-time environment** differs from the **runtime environment** in purpose, privileges, data, packages, and vulnerability patching responsibilities.
2. Accurately use `FROM ... AS`, `COPY --from`, `--target`, `ARG`, `ENV`, `WORKDIR`, `USER`, `ENTRYPOINT`, and BuildKit features such as cache mounts and secret mounts.
3. Design multi-stage Dockerfiles so **compilers, build tools, development dependencies, caches, and credentials are excluded** from the runtime image.
4. Understand why separating stages reduces attack surface but **does not automatically prevent secret leaks, dependency compromise, CVEs in static binaries, application bugs, or host vulnerabilities**.
5. Build a small Go HTTP application from source, run unit tests, package two final targets (`scratch` and distroless), and verify the final images by functionality, UID, filesystem, and network.
6. Apply equivalent patterns for Node.js, Python, Java, and programs needing dynamic libraries, accounting for ABI compatibility, native extensions, and runtime files.
7. Establish CI/CD controls: base digest pinning, dependency locking, SBOM, vulnerability scanning, secret scanning, image signing/provenance, canary, and continuous rebuilding.
8. Diagnose `COPY --from` failures, missing loaders/libraries, CA/DNS issues, file permissions, cache behavior, build targets, and differences caused by BuildKit dependency graph optimization.

## 1. The Problem Multi-Stage Builds Solve

Applications must be **compiled** using compilers, package managers, test tools, and potentially downloaded dependencies. Yet at **runtime**, an application usually needs only the executable or packaged code, specific runtime libraries, and authorized configuration data.

If a single stage handles both building and running, the final image easily drags along:

- Compilers, linkers, header files, SDKs, `git`, `make`, `curl`.
- Unit-test frameworks, linters, development dependencies.
- Source code, package manager caches, intermediate files, and build artifacts.
- Shells and package managers unneeded in production.
- Configuration files or secrets accidentally entering the build context/layers.

Not every such file is a vulnerability. However, **each extra component** increases patch management surface, accidental data exposure, and tools available if an attacker compromises the process.

### 1.1. Two Environments with Distinct Responsibilities

| Evaluation Dimension | Build Environment | Runtime Environment |
|---|---|---|
| Purpose | Transform source/dependencies into a verified artifact | Execute the artifact to serve traffic |
| Tooling | Compiler, package manager, test runner, security tooling | Binary/interpreter and **essential** runtime files |
| Privileges | May need temporary privileges for package installs; CI runner must be controlled | Non-root, drop capabilities, no-new-privileges, restricted filesystem |
| Network | May need access to approved repositories/registries | Minimal egress per business logic |
| Credentials | Build-time tokens, SSH credentials via short-lived secret/identity mechanisms | Separate workload identity and runtime secrets |
| Output Artifact | Binary, bundle, wheels, JAR, native libs | Release image with deterministic digest |
| Observability | Build logs, cache, test results, provenance | Metrics, logs, traces, health checks |
| CVEs to Track | Builder image and CI tools **still require patching** | Final image along with node kernel/runtime **also require patching** |

**Stage separation in a Dockerfile does not protect the CI runner from untrusted code.** `RUN` instructions in the builder actually execute programs in the build environment. For untrusted PRs, apply appropriate runner/sandbox/VM isolation, secret scoping, network controls, and cache isolation.

### 1.2. Architecture Diagram

```mermaid
flowchart LR
    S["Source + lockfile"]
    B["Build stage: compiler, SDK, dependency tools"]
    T["Test stage: unit/integration/security tests"]
    A["Approved artifact"]
    R["Runtime stage: app + required dependencies"]
    Q["SBOM / scan / sign by final digest"]
    D["Registry / Kubernetes deployment"]
    S --> B --> T --> A --> R --> Q --> D
```

Arrows represent the **build and verification workflow**, not runtime syscall flows. At runtime, Linux applications typically share the node's kernel; the image itself does not create an isolated kernel.

### 1.3. Why Not Simply “Delete the Compiler” in the Final Stage?

Example Dockerfile **unsuitable for production**:

```dockerfile
# Illustrates single-stage anti-pattern.
FROM golang:1.25-bookworm
WORKDIR /src
COPY . .
RUN go build -o /app ./cmd/server
RUN rm -rf /usr/local/go /src
EXPOSE 8080
CMD ["/app"]
```

Problems:

1. The final filesystem might hide deleted files, but **earlier layers can still retain the content**; “deleting later” does not erase layer history.
2. OS packages, other interpreters/helpers, and builder configuration can remain in the final image.
3. Installing packages and building as root often leaves the image defaulting to UID 0 if `USER` is omitted.
4. `COPY . .` may accidentally include data that should never reach the builder.
5. The deployed artifact stays tied to a bloated build environment, complicating read-only runtime policies.

In a multi-stage build, the final `FROM` starts a fresh filesystem/image configuration, and only items explicitly selected via `COPY --from` or subsequent commands appear in the final image. **However**, do not assume every secret used during the build is safe; inspect logs, build context, caches, provenance, and artifact sources separately.

## 2. How Multi-Stage Dockerfiles Work

### 2.1. Stages Begin with `FROM`

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM debian:bookworm-slim AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

This illustrates syntax and is **not yet a complete secure Dockerfile**. Each `FROM` starts a new stage. `AS build` and `AS runtime` name stages for stable references rather than relying on numeric indexes.

In this example:

- The builder keeps the Go SDK and source in the **build stage** layers.
- The runtime stage inherits its filesystem/config from `debian:bookworm-slim`.
- `COPY --from=build /out/server /server` pulls the **exact file path** from the builder's filesystem.
- The runtime stage **does not automatically inherit** `WORKDIR`, `ENV`, `USER`, or `ENTRYPOINT` from the builder. If needed, redeclare them in the runtime stage or inherit intentionally via `FROM <stage>`.
- Dynamic libraries required by the binary must still be supplied by the runtime base or copied under control.

### 2.2. `COPY --from` Does Not Copy the Entire Image

Three key points:

1. `COPY --from=build /out/server /server` copies file/directory data, **not source stage user metadata** like `USER` or `ENV`.
2. Copying an entire directory containing source, cache, or secrets can **reintroduce them into runtime**; multi-stage builds do not protect against an overly broad `COPY`.
3. You can copy from another stage, external image, or named context per builder capabilities, but you must govern **sources/digests and access controls** for all sources.

Example:

```dockerfile
# Good when /out holds only the approved binary:
COPY --from=build /out/server /usr/local/bin/server

# Risky when builder /src holds source, .npmrc, .env, cache:
# COPY --from=build /src /app
```

### 2.3. Naming Stages to Avoid Order Dependencies

```dockerfile
FROM golang:1.25-bookworm AS compiler
# ...
FROM compiler AS tests
# ...
FROM scratch AS release
COPY --from=tests /out/server /server
```

If using `COPY --from=0`, inserting a new stage at the top of the Dockerfile can silently shift what is referenced. Names like `compiler`/`tests`/`release` are clearer and easier to review.

**Note:** Stage `FROM compiler AS tests` inherits `compiler`'s filesystem and image config because it builds on a previous stage. Stage `FROM scratch AS release` **does not** inherit the compiler filesystem; it only receives explicitly copied files.

### 2.4. `--target` Selects Which Stage Becomes Output

```bash
# Build a specific stage:
docker build --target compiler -t demo:compiler .
docker build --target tests -t demo:tests .
docker build --target release -t demo:release .
```

`--target` helps with debugging or CI test stages. However:

- Building `--target compiler` produces the **builder image**, not a production artifact.
- Building `--target tests` may include the SDK/test tools; strictly prevent accidental push or deployment.
- Building `--target release` produces the intended final image.
- BuildKit can **skip stages not on the target's dependency path**. Thus, merely defining a `tests` stage does not guarantee it ran before building `release`.

### 2.5. Critical Pitfall: A Test Stage Exists but Never Executes

The following Dockerfile **does not guarantee** `go test` executed when building `release`:

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS tests
RUN go test ./...

FROM scratch AS release
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

**Why?** `release` references `build` directly and does not depend on `tests`. In a BuildKit build graph, `tests` does not need to run to produce `release`.

Two controlled options exist:

- CI runs `docker build --target tests` as a **separate gate** and only builds/pushes release if tests pass.
- Or design `release` to **depend directly** on the `tests` stage output, e.g., `COPY --from=tests /out/server /server` where `tests` inherits the binary and passes tests.

Do not infer from “the Dockerfile has `RUN go test`” that every release was tested. **Verify the actual dependency graph and CI pipeline.**

## 3. What Multi-Stage Builds Do and Do Not Protect Against

### 3.1. Actual Security Value

| Multi-Stage Measure | Achievable Value | Limitations |
|---|---|---|
| Exclude compiler/SDK from runtime | Reduces unneeded tools, footprint, and packages to patch | Does not block malware/RCE inside the application |
| Copy only selected artifacts | Limits source/cache entering final | Overly broad `COPY --from` can still carry sensitive data |
| Separate builder and runtime bases | Allows minimal runtime/distroless/scratch bases | Must test ABI, libraries, TLS/CA, timezones |
| Run test stage | Catches regressions when wired into pipeline/graph | Does not guarantee test coverage or bug-free logic |
| Build non-root runtime | Reduces container execution privileges | Does not make Docker daemon/kubelet rootless |
| Pin base image digest | Pinpoints exact source artifact | Old digests can still carry CVEs |
| Scan/sign final image | Provides provenance and vulnerability state evidence | Signatures do not prove bug-free software |

### 3.2. Where Can Secrets Still Leak?

- **Build context** can send private files, tokens, or `.git` to the builder before any `COPY` runs.
- **`ARG`/`ENV`** are not secret channels; values may appear in history, metadata, logs, or provenance depending on the builder.
- **`RUN echo "$TOKEN"`** can write secrets to build logs, a layer, or cache.
- **`COPY`ing a secret into the builder stage then `rm`** can still leave it in builder layers/cache even if the final image omits it.
- Build tools can transmit credentials over the network or persist them in manager caches.
- Registry/CI systems may store intermediate images/caches or accidentally publish `build`/`tests` targets.

**Principle:** Keep secrets **out of image layers**, supply them only to required execution steps via protected secret/SSH forwarding mechanisms; isolate untrusted CI runners with scoped credentials; review artifacts, caches, logs, and attestations.

### 3.3. The Builder Remains a Risk Asset

Separating the builder from final **does not** absolve responsibility:

1. Patch the builder OS, Go/Node/Python SDKs, git, package managers, and build tools.
2. Control execution privileges of build scripts/dependency install hooks.
3. Restrict runner network egress where possible and verify registry/package sources.
4. Separate unreviewed PR CI from release signing/production credentials.
5. Isolate caches; never let another tenant's PR overwrite cache consumed by trusted builds.
6. Generate SBOM/provenance for the **final artifact** while monitoring CVEs in build tooling that impact outputs.

Never let `RUN npm install` or `RUN curl ... | sh` from unverified sources execute with signing tokens or cloud-admin credentials.

## 4. Repeatable Lab: Go HTTP Service with Test Stage and Two Runtime Targets

### 4.1. Scope, Prerequisites, and Safety

Perform this lab only on an **authorized Linux VM/laptop or CI sandbox**, never running build/run commands directly on production Kubernetes nodes. Required:

- Docker Engine with supported BuildKit/buildx; BuildKit examples use `# syntax=docker/dockerfile:1`.
- Internal registry or access to **organization-approved base images**. Tags in this lesson are **teaching examples**, not claims of being the latest or patched at all times.
- A user terminal authorized to build and run containers in the lab VM. **Access to a rootful Docker socket is highly sensitive**; use a rootless engine or dedicated VM where appropriate.
- No tokens, customer data, or production network endpoints.
- Publish the demo HTTP service only to `127.0.0.1:18080` so an unauthenticated service is not exposed publicly.
- Do not use `--privileged`, `--network=host`, or mount the container runtime socket into the application.

**Outputs:** Two final images from the same source with the test stage wired into the dependency graph:

| Target | Runtime | Primary Files | Purpose |
|---|---|---|---|
| `release-scratch` | `scratch` | Pure Go binary and selected CA bundle | Illustrates a nearly empty runtime filesystem |
| `release-distroless` | Distroless static | Go binary + distroless runtime files | Compares with a dedicated shell-less runtime |

If the VM lacks authorized Docker access, complete the lesson at the level of **Dockerfile review and expected-result analysis** without escalating privileges or altering the daemon.

### 4.2. Standalone Project Layout in Learner's Workspace

The files below are **illustrative content for learners to create in their own lab directory**, not instructions to modify course files.

```text
secure-multistage-lab/
├── go.mod
├── cmd/
│   └── server/
│       ├── main.go
│       └── main_test.go
├── Dockerfile
└── .dockerignore
```

This sample uses only the Go standard library, avoiding third-party module downloads. Real projects require `go.sum`, dependency lock/checksums, and module provenance verification.

### 4.3. `go.mod`

```go
module example.com/secure-multistage-lab

go 1.24
```

`go 1.24` is only the minimum language directive for the sample code. In production, choose a supported, patched toolchain rather than clinging to an outdated compiler just because an initial Dockerfile used it.

### 4.4. `cmd/server/main.go`: Shell-Free HTTP Application

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os/signal"
    "syscall"
    "time"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("secure multistage lab\n"))
    })
    return mux
}

func main() {
    srv := &http.Server{
        Addr:              ":8080",
        Handler:           newHandler(),
        ReadHeaderTimeout: 5 * time.Second,
    }

    ctx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer stop()

    go func() {
        <-ctx.Done()
        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 10*time.Second,
        )
        defer cancel()
        if err := srv.Shutdown(shutdownCtx); err != nil {
            log.Printf("shutdown failed: %v", err)
        }
    }()

    log.Printf("serving on %s", srv.Addr)
    if err := srv.ListenAndServe(); err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
```

The app is intentionally minimal:

- Needs no compiler, `bash`, `curl`, or package manager at runtime.
- Returns `200 OK` from `/healthz` and `/`.
- Uses port 8080 so it can run under an unprivileged UID.
- Logs to stdout/stderr without writing to the root filesystem.
- Listens for SIGTERM/INT for controlled shutdown.
- Creates no accounts, calls no external systems, and reads no secrets.

This is **not a complete production HTTP server**. Real products require authentication, authorization, request body limits, TLS/network controls, timeouts, and application defenses matching their threat model.

### 4.5. `cmd/server/main_test.go`: Mandatory Tests

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", rec.Code)
    }
    if rec.Body.String() != "ok\n" {
        t.Fatalf("unexpected body: %q", rec.Body.String())
    }
}

func TestRoot(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", rec.Code)
    }
    if rec.Body.String() != "secure multistage lab\n" {
        t.Fatalf("unexpected body: %q", rec.Body.String())
    }
}
```

**Why add a test stage?** It proves the release target is only built if at least the current source's unit tests pass. Builder tests **do not replace** integration/runtime testing of the final image.

### 4.6. `.dockerignore`: Do Not Send Every Repository File to the Builder

```text
.git
.gitignore
.env
.env.*
*.pem
*.key
*.p12
*.pfx
*.log
coverage
dist
build
node_modules
.cache
Dockerfile.debug
```

Tailor the ignore file to the real project. It is not enough to protect secrets if the repository/source itself contains them, or if the builder reads extra sources/contexts. Never place secrets into source/build context in the first place; enforce secret scanning and CI credential management.

### 4.7. Complete Dockerfile: Build → Tests → Two Releases

```dockerfile
# syntax=docker/dockerfile:1
#
# Lab: tags are examples only. In CI/production,
# pin both builder and runtime bases by verified digest.

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

COPY go.mod ./
COPY cmd/ ./cmd/

ARG TARGETOS
ARG TARGETARCH

# Prove CA source exists when copying into scratch.
RUN test -r /etc/ssl/certs/ca-certificates.crt

# BuildKit build cache; do not put compiler cache into runtime image.
RUN --mount=type=cache,target=/root/.cache/go-build \
    mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -ldflags="-s -w" \
    -o /out/server ./cmd/server

# Stage inherits builder, runs unit tests and static checks.
FROM build AS tests
RUN --mount=type=cache,target=/root/.cache/go-build \
    go test ./... && go vet ./...

# Final artifact A: copied files only.
FROM scratch AS release-scratch
COPY --from=tests /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]

# Final artifact B: distroless static runtime instead of scratch.
FROM gcr.io/distroless/static-debian12:nonroot AS release-distroless
COPY --from=tests /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Why do both runtime targets actually depend on tests?** Both run `COPY --from=tests /out/server /server`. To extract the file from `tests`, the builder must resolve the dependency graph including `tests`; `RUN go test ... && go vet ...` must succeed for that graph (or hit a valid cache for identical inputs).

**Limitations to understand:**

- `--platform=$BUILDPLATFORM` and `TARGETOS`/`TARGETARCH` rely on BuildKit automatic platform args; verify builder support when cross-building.
- For pure Go apps, `CGO_ENABLED=0` yields a static binary suitable for `scratch`; **do not apply blindly** to dependencies requiring CGO.
- `go test` runs on the **build platform** of `tests`. It checks basic logic but **does not prove** a cross-compiled binary runs on a different target architecture. Test the final image on the real target runtime.
- Both `golang:1.25-bookworm` and `static-debian12:nonroot` are **structural examples**, not assertions of latest/supported tags. Choose supported streams and pin real digests.
- `scratch` has no shell, package manager, dynamic loader, or default `/etc/passwd`; the binary and data files must be self-sufficient.
- `COPY` from `tests` brings the binary, **not** the tests stage toolchain.
- `USER 65532:65532` uses numeric UID/GID, avoiding user DB dependency if the app needs no name lookups.

### 4.8. Building Each Target and Understanding What Happens

These commands are **for the learner's lab VM**, not instructions to run on a documentation host:

```bash
# From secure-multistage-lab directory, with an approved builder:
docker buildx version

# Inspect test target; output still includes the Go toolchain.
docker build --target tests -t secure-lab:tests .

# Build final release targets separately.
docker build --target release-scratch -t secure-lab:scratch .
docker build --target release-distroless -t secure-lab:distroless .

# Observe built images:
docker image ls secure-lab
```

When building `release-scratch` or `release-distroless`, the test stage is a dependency. However, BuildKit can **reuse valid cached results** if source/dependencies/commands haven't changed; a “cache hit” does not necessarily re-execute the test runner each time. CI must tie test evidence to commits, inputs, and the final digest, and control cache trust in untrusted environments.

Do not push `secure-lab:tests` or `secure-lab:build` to a production registry. In CI, enforce explicit rules allowing only gated final release targets to be exported/pushed.

### 4.9. Running the HTTP Demo with Least Privilege

Run **one** image at a time to avoid port conflicts:

```bash
docker run -d \
  --name secure-multistage-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  secure-lab:scratch

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
curl --max-time 5 -fsS http://127.0.0.1:18080/
docker logs secure-multistage-demo
```

Expected output is `ok` and `secure multistage lab`. The demo uses no database, secrets, or public HTTP endpoints; never publish on `0.0.0.0` or a public IP.

Clean up the container cleanly and test distroless:

```bash
docker stop secure-multistage-demo
docker rm secure-multistage-demo

docker run -d \
  --name secure-multistage-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  secure-lab:distroless

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
docker logs secure-multistage-demo

docker stop secure-multistage-demo
docker rm secure-multistage-demo
```

Never run `docker system prune -a --volumes` to clean up a lab as it can destroy unrelated images/volumes/containers. Docker resource limits do not automatically prove enforcement across all rootless cgroup configurations; verify real runtime/cgroup limits when isolating untrusted workloads.

### 4.10. Why Not Choose a Shell-Enabled Image for Convenience?

Designing a shell-less final image removes unneeded runtime components; however:

- **Lacking a shell does not prove RCE is impossible.**
- Apps still need security tests, network controls, least privilege, and host patching.
- Debugging must rely on `docker logs`, `inspect`, metrics, traces, or managed debug images/ephemeral containers.
- Never use `docker exec ... /bin/sh` as a “PASS” requirement for `scratch`/distroless images.

## 5. Controlling Data Boundaries Between Stages

### 5.1. Classifying What Is Allowed into Runtime

An ideal runtime image should not carry the **entire build directory**; instead, maintain a list of files needed to run the app:

| File Category | Usually in Builder | Needed at Runtime? | Rule |
|---|---|---|---|
| Compiler/SDK, headers, static analyzers | Yes | Typically no | Do not copy to runtime unless functionally needed |
| Source and test files | Yes | Typically no | Do not blindly `COPY --from=build /src /app` |
| Executable or bundled app | Yes | Yes | Copy only tested artifacts |
| Shared libraries/loader | Yes or provided by runtime base | Yes if dynamic binary needs them | Exact ABI, version, and architecture |
| CA certificates | Sometimes in builder | Yes if TLS client needs them | Use trusted store, ensure update path |
| Timezone/locale/fonts/templates | Sometimes in builder | Depends on actual need | Test code paths; do not copy all by default |
| `/etc/passwd`, `/etc/group` | Yes in distro builder | Yes if app performs user lookup | Create minimal metadata; never copy host `/etc/shadow` |
| Package manager caches | Yes | No | Never copy to runtime; protect cache/build runner too |
| Build-time SSH/tokens | Temporarily supplied | **No** | Never persist in layers/context/logs |
| Runtime secrets | Not baked into image | Needed when process runs | Inject via workload identity or secrets manager per policy |
| SBOM/provenance/signatures | Generated or bound to build | Not necessarily inside rootfs | Bind to final digest and registry/attestation |

**Review question:** If `COPY --from` copies an entire directory, who has evidence it contains no `.env`, private keys, fetched external code caches, sensitive test fixtures, or unneeded files? If none exists, copy specific file paths.

### 5.2. Distinguishing Stage Images, Final Images, and Cache Artifacts

- The `build` stage has its own filesystem and layers, which may be stored by the builder/cache.
- The `tests` stage inherits `build`'s filesystem and may also retain source, SDK, tools, and logs.
- `release-scratch` receives only files passed via `COPY --from` into `scratch` rootfs.
- `release-distroless` has the distroless base filesystem plus `COPY`-added files.
- CI/registries may store **cache manifests/layers** separately from the final image when using cache exporters; cache protection and retention are separate responsibilities.

A final image lacking `go.mod`/`.git` does not prove the build server never received them. Distinguish **artifact release risk** from **build environment risk**.

### 5.3. Stage Names Can Collide with Other Image Names

`COPY --from=build` prefers an existing named stage; `--from` syntax can also point to another image or context depending on the builder. Therefore:

- Use unambiguous stage names that do not look like registry images.
- Verify all external sources and pin digests if sourced from a registry.
- Reject `COPY --from=random/unverified:latest` in pipelines requiring strict provenance.
- With named contexts, restrict CI-passed sources so builders cannot unexpectedly pull artifacts outside the trust boundary.

### 5.4. File Resources Are More Than Just Bytes

When copying files, metadata like mode/ownership affects execution. Example:

```dockerfile
FROM scratch
COPY --from=build --chown=65532:65532 \
    --chmod=0555 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

This snippet is for environments **supporting those flags**. `--chmod` is a Dockerfile frontend/BuildKit feature whose version support must be checked; you can alternatively preserve executable permissions set during build. `COPY --chown` and `USER` interact with, but do not replace, volume write permissions and user namespace mappings.

**There is no shell in `scratch` to run `chmod` at runtime.** Adjust modes/owners in the builder or via supported `COPY --chown/--chmod` flags.

### 5.5. Never Add `RUN apt install` to the Runtime Stage Just to Patch Missing Files

If `release-scratch` lacks a shared library or CA bundle, the proper fix is:

1. Identify the **exact dependency** via ELF/app behavior.
2. Choose a compatible runtime base or copy controlled files.
3. Add build tests for TLS/DNS/ABI and file permissions.
4. Rebuild and re-scan the final image.

Putting a compiler or package manager back into the runtime stage “for testing convenience” defeats environment separation. On distroless/scratch, shell-form `RUN` fails due to the absent shell.

## 6. BuildKit Secrets: Proper Use and Limitations

### 6.1. Why `ARG`/`ENV` Are Not Secret Mechanisms

**Anti-pattern** example—never run in real CI:

```dockerfile
# DANGEROUS: can leak credentials into metadata/history/logs.
ARG PRIVATE_TOKEN
RUN curl -H "Authorization: Bearer $PRIVATE_TOKEN" \
    https://packages.example.invalid/private/file -o /tmp/file
```

Even if the token is absent from the final rootfs, values can enter build metadata, provenance, logs, caches, or tool output. Never use `--build-arg PRIVATE_TOKEN=...` to pass credentials into builds.

### 6.2. Secret Mounts Are Scoped to a Single `RUN`

BuildKit supports secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# Structural example; script is not provided and not directly runnable.
RUN --mount=type=secret,id=private_repo_token,required=true \
    /usr/local/bin/fetch-verified-dependency \
    --token-file /run/secrets/private_repo_token
```

In CI, configure secrets from a secrets manager via builder-supported interfaces, e.g.:

```bash
# Reference pattern when secret exists at an approved lab path:
# docker build --secret id=private_repo_token,src=/safe/path/token \
#   --target release -t registry.example.com/app:reviewed .
```

**Understand accurately:**

- Secret mounts are not automatically `COPY`'d into the final image and are not designed to persist as layers.
- However, the `RUN` script **can still read and write the token** to output, logs, cache, or artifacts; secrets are not protected from untrusted scripts.
- `required=true` causes the build step to fail if the secret is missing rather than silently pulling from an unauthenticated source.
- Supplied secrets must be narrowly scoped, short-lived, and absent from source repositories.
- Do not install a helper that fetches and executes unverified code just because BuildKit secret mounts are enabled.

### 6.3. SSH Forwarding

If a build must clone a private repo over SSH, BuildKit offers `RUN --mount=type=ssh`; CI provides the SSH agent/identity per policy:

```dockerfile
# Fragment inside a builder stage with approved git/SSH client:
RUN --mount=type=ssh,required=true \
    git clone --depth=1 \
    ssh://git@example.invalid/team/private-dependency.git \
    /tmp/private-dependency
```

This example **must not be run verbatim**: the URL is illustrative, and real builds need host key verification/known_hosts, source commit/tag pinning, network permissions, licensing, and governance. Never disable `StrictHostKeyChecking` to “make CI pass.”

SSH mounts reduce copying private keys into layers, yet risk remains if untrusted build scripts or dependency installers abuse the agent to reach unintended targets. Use dedicated build identities and restrict repositories and network access.

### 6.4. Runtime Secrets Differ from Build-Time Secrets

| Secret | Who Uses It? | Where Does It Belong? |
|---|---|---|
| Token to read private packages at build time | Scoped builder stage | Secret mount/SSH forwarding, absent from final image |
| Registry push token for release pipeline | CI release stage | CI identity/credential store, never given to arbitrary source builds |
| Database credentials at service runtime | Runtime workload | Secrets manager / Workload Identity / Secret volume per policy |
| Signing key | Authorized signing/release service | KMS/HSM or supported identity-based signing; never mounted in CI PR jobs |
| Public CA certificate | TLS verification | Managed trust store/runtime image or config; **not a private secret** |

Never pass database passwords via `ARG` into runtime `ENV` to “save” on Kubernetes Secrets. Enforce trust boundaries across builder, registry, and workload.

## 7. Caching in Multi-Stage Builds: Faster but Must Be Controlled

### 7.1. How Does Build Cache Live Outside the Runtime Image?

BuildKit caches instruction/layer results and dedicated cache directories. In the Go Dockerfile from section 4:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server
```

Cache mounts let toolchains reuse compilation artifacts. They are **not committed into the final runtime layer**, yet cache contents persist on the builder backend and require dedicated security policies.

### 7.2. `COPY` Ordering Determines Cache Invalidation

In projects with dependencies, a common pattern is:

```dockerfile
FROM node:24-bookworm AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY src/ ./src/
RUN npm run build
```

Modifying only files in `src/` lets dependency installation reuse cache if lockfile/package inputs stay unchanged. However:

- The lockfile must be governed and `npm ci` must use valid registry/lock integrity.
- `npm ci` and package lifecycle scripts **can execute code from dependencies**; sandbox/CI trust boundaries remain vital.
- `COPY src/` must match project layout; package scripts may need other config files explicitly copied.
- Caching does not guarantee dependencies remain CVE-free; enforce rescanning and refresh policies.

### 7.3. Cache Types and Distinct Risks

| Cache | Where It Lives | Risk |
|---|---|---|
| Layer cache | Builder daemon and possibly remote cache | Data from intermediate layers can be stored/exported |
| Cache mount | Builder backend (e.g., Go/npm/pip cache) | May contain source, package metadata, credentials, or untrusted artifacts |
| Remote `--cache-to` | Configured registry/object store | Can be shared across trust domains if policy is lax |
| CI workspace cache | Runner filesystem or CI platform | Cache poisoning, file leaks across jobs/branches/tenants |
| Runtime image layers | Registry and worker node image cache | Should contain only approved artifacts; never hold build secrets |

**Warning:** BuildKit registry cache `mode=max` can export more intermediate build results than `mode=min` depending on the cache exporter. **Never export builder cache from pipelines handling secrets or sensitive code to public registries** without reviewing layer/cache policies. Multi-stage controls only the final image, not cache exports.

### 7.4. Cache Poisoning and Untrusted Sources

A pipeline building unreviewed PRs can taint dependency caches, script artifacts, or registry caches consumed by trusted releases if:

- Shared cache keys span untrusted and trusted builds.
- Broad write permissions exist on remote caches.
- Checksums/lockfiles/package sources go unverified.
- Caches populated in over-privileged environments are reused.

**Mitigations:** partition cache namespaces and read/write permissions by branch/trust tier, prefer content-addressed verified dependencies, use ephemeral CI runners for untrusted code, and record provenance. Do not treat `docker build --no-cache` as a complete solution: it removes cache speed without fixing upstream dependency compromise.

### 7.5. When Should Cache Be Disabled for Investigation?

`--no-cache` can be used in a lab VM to reproduce caching issues, keeping in mind:

- Output can still vary if base tags lack digest pins or upstream package repos change.
- An uncached build may pull newer dependency versions or hit different mirrors if dependencies are unlocked.
- Do not treat “uncached build succeeded” as proof that the artifact is reproducible or CVE-free.

Best practice is **pinning inputs, documenting cache policies, and invalidating on CVEs/advisories**, rather than toggling cache ad hoc.

## 8. Build Inputs: Digest Pinning, Reproducibility, and Cross-Platform

### 8.1. Pin Digests of Every Critical Base Stage

```dockerfile
# Illustrative fragment; DIGEST_* are placeholders—DO NOT run verbatim.
FROM golang:1.25-bookworm@sha256:REPLACE_WITH_REAL_BUILDER_DIGEST AS build
# ...
FROM gcr.io/distroless/static-debian12:nonroot@sha256:REPLACE_WITH_REAL_RUNTIME_DIGEST AS release
# ...
```

In real CI, pin **real digests**, verify vendor/source, and schedule periodic jobs to propose updated digests. **Digests do not auto-update** when CVEs emerge; stale digests retain bugs longer than moving tags if no update workflow exists.

### 8.2. Reproducibility Is a Conditional Goal

Even with identical source commits and dependency locks, outputs can vary due to:

- Builder version, compiler flags, environment, and base digest.
- Timestamps, locale, timezone, random seeds, or build IDs.
- External network responses, package repositories, or generated code.
- Build args/target OS, architecture, CPU feature flags.
- Toolchain/path/VCS metadata embedded in binaries.
- File ordering, filesystem metadata, and tar/layer serialization.

Go flags like `-trimpath` and `-buildvcs=false` reduce some differences, **without guaranteeing all builds are byte-for-byte identical**. Strict reproducibility requires hash/digest comparisons and controlling every input.

### 8.3. Multi-Platform Builds and Stage Platforms

Key BuildKit variables:

| Variable | Role |
|---|---|
| `BUILDPLATFORM` | Architecture/platform where the builder executes |
| `TARGETPLATFORM` | Target platform for the final image |
| `TARGETOS` | Target OS, e.g., `linux` |
| `TARGETARCH` | Target architecture, e.g., `amd64`/`arm64` |

`FROM --platform=$BUILDPLATFORM` runs the compiler natively on the build host while `GOOS=$TARGETOS GOARCH=$TARGETARCH` cross-compiles the executable. With pure Go and `CGO_ENABLED=0`, this works cleanly; with C/C++/native extensions, cross-toolchains/ABIs/sysroots/testing are far more complex.

In a lab VM:

```bash
# Illustrates single-platform build; VM and buildx must support it.
docker buildx build \
  --platform linux/amd64 \
  --target release-scratch \
  --load \
  -t secure-lab:amd64 .

# For multi-platform build pushed to an approved registry:
# docker buildx build --platform linux/amd64,linux/arm64 \
#   --target release-scratch --push \
#   -t registry.example.com/lab/server:reviewed .
```

**Do not run `--push` without registry authorization/approval.** Docker buildx supports different exporters; `--load` generally suits a single platform in default setups, while multi-platform local store support depends on backend configuration.

### 8.4. Image Indexes and Per-Platform Manifests

A multi-platform tag can point to an **OCI image index**. Each architecture has its own manifest/digest and corresponding binary. When attaching SBOMs/signatures/admission policies:

- Distinguish whether a digest refers to the index or a single-platform manifest.
- Verify the index enumerates all expected platforms.
- Test actual images on both `linux/amd64` and `linux/arm64` if production runs both.
- Reconcile toolchain/OS/ABI for each target.
- Do not infer from `:multiarch` that the app was built/tested for every platform.

### 8.5. Distinguish “Pinning Inputs” from “Freezing CVEs”

A pinned builder image can have new vulnerabilities disclosed after release. A sound policy:

1. Pin digests to know what was used.
2. Scan and monitor advisories over time.
3. Rebuild when patches release, even if app source hasn't changed.
4. Re-test and re-sign the final image under the new digest.
5. Roll out with monitoring and rollback capability.

Thus, **digest pinning and dependency updates are complementary**, not contradictory.

## 9. Applying Multi-Stage Patterns Across Ecosystems

Pure Go is convenient because it can yield near-static binaries. For Node.js, Python, Java, .NET, and C/C++, the core rule remains **separating build/test tooling from runtime**, though artifacts and required files differ.

### 9.1. Node.js and TypeScript: Separating Dev Dependencies, Build Outputs, and Prod Dependencies

**Sketch for a project with `package.json`, `package-lock.json`, `src/`, `build`/`test` scripts, and `dist/server.js` artifact**:

```dockerfile
# Educational example: select vendor-supported tags/digests in deployment.
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY tsconfig.json ./
COPY src/ ./src/
RUN npm run build && npm test

FROM node:24-bookworm AS production-dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
COPY --from=production-dependencies /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

**Points to verify:**

- `npm ci` uses the lockfile and fits CI better than `npm install` when failing on manifest/lockfile mismatches.
- `npm ci --omit=dev` avoids copying compile/test packages to runtime, **yet** dependency lifecycle scripts can still run in the build stage.
- `FROM build` and `COPY --from=build` establish dependencies ensuring `build` executes; if tests sit in that `RUN`, failures block the runtime target.
- Native modules (`.node`) may require matching compilers/ABI/`glibc`; `bookworm-slim` runtime does not automatically include every builder shared library.
- `node:...-slim` is not necessarily distroless and retains some userland; this illustrates **stage separation**, not maximum minimization.
- `USER node` requires the image to have user `node`; switching to distroless/scratch requires checking the user DB or using numeric UIDs.
- `COPY src/` and `tsconfig.json` are illustrative; real apps may need templates, static assets, generated code, certificates, and schemas.

**Never copy `node_modules` from a developer machine** into an image: native modules may target the wrong OS/arch and carry unvetted dependencies. Install dependencies inside a verified build environment.

### 9.2. Python: Copying a Virtual Environment While Preserving Runtime Compatibility

For Python, artifacts include source/bytecode and a virtual environment (`venv`) holding Python packages. Example **for an app with `requirements.txt` and `app/main.py`**, needing a matching Python runtime:

```dockerfile
# Example; pin real digests/versions in CI.
FROM python:3.13-slim-bookworm AS dependencies
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
ENV PATH="/opt/venv/bin:$PATH"
COPY --from=dependencies /opt/venv /opt/venv
COPY app/ ./app/
USER 65532:65532
CMD ["python", "-m", "app.main"]
```

This is a structural reference and **lacks source and pinned requirements to run verbatim**.

Warnings:

1. Builder and runtime must share the Python line/ABI, `/opt/venv` path, and required native dependencies.
2. Packages like `psycopg`, `cryptography`, `numpy`, or other C extensions may require matching binary wheels/shared libraries.
3. Unpinned/unhashed `pip install` can fetch different artifacts across builds. Use pinned requirements/lockfiles, checksums, trusted indexes, and appropriate policies.
4. A Python runtime image includes the interpreter, stdlib, and some OS packages; removing compilers from runtime does not make it distroless.
5. Non-root users may need `PYTHONDONTWRITEBYTECODE=1` or writable temp/cache directories; never fix with `USER root`.
6. For distroless Python, choose a runtime providing Python and ABI-compatible native modules; `scratch` does not include an interpreter.

### 9.3. Java: Moving the JAR to a JRE Instead of Keeping JDK/Maven

```dockerfile
# Fragment illustrating stage roles; replace bases/versions and JAR paths
# according to your project, build tool, and vendor docs.
FROM maven:REVIEWED_JDK_MAVEN_TAG AS build
WORKDIR /src
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B verify

FROM eclipse-temurin:REVIEWED_JRE_TAG AS runtime
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 65532:65532
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Do not run this Dockerfile fragment verbatim**, as tags/paths are placeholders. The goal is clarifying:

- The builder has the JDK, Maven, and dependency resolution.
- The runtime needs a JRE or purposefully built Java runtime, **not the compiler/Maven**.
- Custom runtimes can be built with `jlink` if the app and JDK modules fit; not every Java app works with a tiny fixed module set.
- Many Java apps need timezones, CA certificates, fonts, locales, native libraries, or Java agents; omitting them causes runtime errors even when the JAR is present.
- `mvn verify` runs tests per project configuration. If profiles skip tests or pipelines pass `-DskipTests`, the gate's meaning changes; inspect build evidence.
- Pin Maven plugins/dependencies, protect `settings.xml`/registry credentials, and never copy `~/.m2/settings.xml` into the final image.

### 9.4. C/C++: Runtime ABI and Shared Libraries Form the Primary Boundary

C/C++ programs may link dynamically and require `glibc`, `libstdc++`, `libgcc_s`, or app-specific libraries. Multi-stage builds typically:

1. Build in a toolchain image with compiler, headers, CMake/Ninja, linker.
2. Run tests/static analysis in the build or target environment.
3. Inspect ELF `PT_INTERP`, `DT_NEEDED`, architecture, and ABI.
4. Select a runtime image providing compatible loader/shared libs.
5. Copy only the executable, config, and strictly required libs; scan transitive dependencies.

```bash
# On builder/Linux lab, for trusted binaries:
readelf -h ./app
readelf -l ./app | grep -A1 INTERP || true
readelf -d ./app | grep NEEDED || true
```

Never run `ldd` on untrusted executables; some `ldd` implementations can execute code. Use `readelf`/`objdump` when inspecting untrusted artifacts.

**Distinguish glibc from musl:** a binary compiled on Debian/glibc will not automatically run on Alpine/musl just because Alpine is smaller. Transitive dependencies, `dlopen` plugins, libnss, timezones, and DNS may all be required.

### 9.5. Rust and .NET: Minimize Only When Artifacts Satisfy Requirements

| Ecosystem | Build Pattern | What to Verify at Runtime |
|---|---|---|
| Rust | `cargo build --release` in SDK/build image, copy executable to runtime | Target ABI, OpenSSL/native libs, `musl`/`glibc`, CA/trust store |
| .NET | `dotnet restore/build/test/publish` in SDK image, copy publish output to ASP.NET/.NET runtime-only image | Target framework, native dependencies, Globalization/ICU, TLS, filesystem |
| .NET Native AOT | Publish native artifact for supported platform | Do not assume all apps/NuGet packages support AOT/static |
| Go CGO | Cross-build with C toolchain/target sysroot as needed | Dynamic loader/shared libs, NSS, and DNS |

Never apply `FROM scratch` to a dynamic artifact or JavaScript/Python code without providing its full runtime. Ensure a **functionally valid execution environment first**, then strip unneeded parts.

### 9.6. How to Review a Dockerfile in an Unfamiliar Language

Ask six questions:

1. What are the compiler/builder tools and which stage contains them?
2. Is the build artifact a binary, bundle, JAR, wheel, venv, or directory?
3. What interpreter, dynamic loader, or data files does the runtime require?
4. Is the test stage genuinely a dependency of the release target or an explicit CI gate?
5. Could secrets/source/cache leak to runtime through overly broad `COPY` instructions?
6. Under what user/privileges does the final image run, and how is it scanned/evaluated/rolled back?

**Do not conclude “multi-stage compliant” solely because a Dockerfile contains more than one `FROM`.** Base evaluations on the final artifact and pipeline evidence.

## 10. Hardening the Runtime Image After Stage Separation

### 10.1. `USER` Must Appear in the Release Stage

A frequent mistake:

```dockerfile
FROM golang:1.25-bookworm AS build
USER 10001:10001
# ...

FROM debian:bookworm-slim AS release
COPY --from=build /out/server /server
# Forgot USER in release: image may run as UID 0 per base!
ENTRYPOINT ["/server"]
```

**Why?** `FROM debian...` starts a new stage; the builder's `USER` is not inherited. Declare and verify `USER` directly in the **final release target**.

Example:

```dockerfile
FROM scratch AS release
COPY --from=tests /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Numeric UID/GID does not require user entries in `/etc/passwd` if the app performs no username/home lookups. However, if the app uses writable directories, design volume ownership accordingly.

### 10.2. Separate Image Hardening from Container Runtime Policy

| Inside Image/Dockerfile | Runtime/Kubernetes Must Configure Independently |
|---|---|
| Minimal unneeded components, `USER`, proper `ENTRYPOINT` | `runAsNonRoot`, `allowPrivilegeEscalation: false` |
| File permissions, no secrets, read-only app files | `readOnlyRootFilesystem: true` and dedicated writable volumes |
| Port 8080, protocol/app health endpoint | Port publishing/Service/Ingress, NetworkPolicy, app authentication |
| SBOM, digest, provenance/image signature | Admission image verification, RBAC, and service accounts |
| Binary compatible with target runtime | Kernel, container runtime, CNI/CSI, and node patching |
| No shell/package manager at runtime | Seccomp, AppArmor/SELinux, drop capabilities, cgroup limits |

**Multi-stage builds do not automatically drop capabilities or enable seccomp.** Those privileges are configured by the runtime/cluster, independent of whether the image contains a compiler.

### 10.3. Entrypoint and Signals

Prefer:

```dockerfile
ENTRYPOINT ["/server"]
```

Instead of:

```dockerfile
# Unsuitable for scratch/distroless lacking /bin/sh:
ENTRYPOINT /server
```

Shell-form typically invokes `/bin/sh -c`; without a shell, the container fails to start. Even with a shell, shell-form alters signal forwarding and PID 1 behavior. Exec-form invokes the program directly so it receives termination signals per runtime behavior.

**Writing exec-form alone is not enough:** the app must also handle SIGTERM, shutdown timeouts, and child processes cleanly. Test stopping/restarting against the real runtime and Kubernetes grace periods.

### 10.4. Writable Files and `readOnlyRootFilesystem`

Dockerfiles specify files inside the image; `readOnlyRootFilesystem: true` is a runtime policy making the root filesystem read-only. If an app needs `/tmp`, caches, Unix sockets, or uploads:

- Provide dedicated scoped writable directories/`tmpfs`/volumes with appropriate owners.
- Never mount the host's `/` or `$HOME` to work around permissions.
- Never run as root just because an app writes to the wrong path.
- For business data, use backed PVCs instead of the writable container layer.

### 10.5. CA, DNS, and Timezones

`scratch` contains only copied files; distroless may provide trust stores/runtime data depending on the image. When moving from builder-base to runtime:

- Outbound TLS requires a trusted root CA bundle.
- DNS may rely on runtime-provided `/etc/resolv.conf`, yet language-specific resolver behavior still needs testing.
- Timezone data may be missing; use UTC or add zoneinfo if required.
- Apps calling `getpwnam`/username lookups may require a minimal `/etc/passwd`.
- Shared libraries and dynamic loaders must exist if the binary is not static.

**Never fix TLS errors by disabling certificate verification**, or fix filesystem errors with `chmod 777`; that turns compatibility gaps into security vulnerabilities.

## 11. Inspecting and Analyzing the Final Image

### 11.1. Image Inspect, History, and Layer Content

In the lab VM with built images:

```bash
docker image inspect secure-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} user={{.Config.User}}'
docker image inspect secure-lab:distroless \
  --format '{{.Os}}/{{.Architecture}} user={{.Config.User}}'
docker history --no-trunc secure-lab:scratch
docker history --no-trunc secure-lab:distroless
```

These commands help:

- Verify target image architecture, configured user, and history metadata.
- Compare final targets and inspect commands in final layer history.
- Spot anti-patterns like `ENV TOKEN=...` baked into image config.

**Not enough to prove zero secrets:** scan all final layers/config, build context, intermediate caches, and logs per policy. A secret absent from the final image yet printed to public CI logs is still an incident.

### 11.2. Why Image Size Is Not the Sole Security Metric

A tiny static binary can still embed vulnerable linkable code. Conversely, a larger runtime-only image might be better patched and scanned by its publisher.

Compare across:

| Metric | What It Reflects | What It Does Not Reflect |
|---|---|---|
| Compressed image size | Registry transfer payload per layer compression | Absolute safety or runtime memory |
| Layer count | Number of artifact layers | Reliable CVE count or dependency count |
| OS package count | Packages detected by scanner | Libraries/modules embedded in static binaries |
| Scanner findings | Vulnerabilities known to tool under current DB | Logic bugs, exploit paths, host kernel CVEs |
| Cold start time | Combined pull/cache/startup in test environment | Privilege boundaries |
| UID in image config | Intended execution privilege | Runtime admission or actual running process |
| Signature | Who signed the artifact/digest | Whether the artifact is bug-free |

### 11.3. Do Not Confuse Source Artifacts with Runtime Artifacts

An SBOM generated from `go.mod` may list build-time dependencies absent from final. An SBOM scanning only the final filesystem might miss Go modules embedded inside the executable.

Therefore:

1. Capture build metadata/SBOM from builder dependency resolution.
2. Run image scans/SBOMs on the **final release target**.
3. Use tools capable of inspecting language binaries/modules.
4. Link everything via source commit, artifact hash, image digest, and provenance.
5. Evaluate CVEs by advisory/version/distribution—not raw scores alone.

**“0 OS packages” in `scratch` does not equal “0 dependencies” or “0 CVEs.”**

## 12. SBOM, CVE Scanning, Image Signing, and Provenance in Pipelines

### 12.1. Four Questions a Pipeline Must Answer

| Question | Required Data | Limitations |
|---|---|---|
| **Where did this image come from?** | Source commit, build definition, builder identity, approved base digests | Recording source does not prove source trustworthiness |
| **What is inside the image?** | Final image SBOM and build/dependency SBOM | Scanners may miss static modules |
| **Are there known vulnerabilities?** | Version/distro-specific CVEs/advisories + reachability/risk review | CVSS does not replace exploitability conditions |
| **Which artifact is running?** | Signed/admission-verified digest, runtime imageID/manifest | Tags can point to different digests |

### 12.2. Build Stage SBOM Differs from Runtime Stage SBOM

Suppose the builder holds the Go SDK, compiler/linker, `git`, and test libraries, while final `scratch` copies only the binary and CA bundle.

- Scanning the **builder image** reports many CVEs in build packages absent from the final filesystem.
- Scanning only **final scratch** with an OS-package-DB scanner can miss Go modules/toolchain metadata embedded in the binary.
- If the static binary contains a vulnerable dependency, lacking `dpkg`/`apk` **does not remove the dependency**.
- If the builder has a CVE letting an attacker compromise the build process, **artifact integrity** still requires evaluation even if the final image lacks the buggy package.

**Better evidence:** generate source/build dependency SBOMs and scan the final artifact, tying them together by source commit, toolchain version, module graph, and final image digest.

### 12.3. Example Using Approved SBOM/Scanner Tools

If the lab environment includes administrator-approved tooling:

```bash
# Example SBOM generation option (Syft) when available:
syft secure-lab:scratch -o spdx-json > sbom-scratch.spdx.json
syft secure-lab:distroless -o spdx-json > sbom-distroless.spdx.json

# Example CVE scanning option (Trivy) when available:
trivy image secure-lab:scratch
trivy image secure-lab:distroless
```

These are **example options**, not mandates to install every tool simultaneously. Syntax, registry/local support, Go binary detection scope, and DB config vary by version; consult your actual tool manual.

When interpreting output:

1. Did the scanner recognize the Go binary, toolchain, and module metadata?
2. Is there an OS package database, and did the scanner warn of coverage gaps?
3. Which advisories apply to the exact version/distro/arch?
4. Did the distro backport a patch despite a lower upstream version string?
5. Which code paths do the CVEs affect, and are exploitability or mitigations relevant?
6. To which **final image digest** are the SBOM/scan bound?

Never suppress a batch of CVEs simply because an image is called `distroless`. Every exception needs scope, owner, justification, and review expiry.

### 12.4. Image Signing and Attestation

Once a final image digest is built, CI can use organization-supported tooling like Sigstore/cosign to:

- Sign the image under a verified build/release identity.
- Attach or reference the SBOM per policy.
- Publish provenance/attestations describing source and build process.
- Let admission controllers verify signer identity, allowed registries, and policies prior to deployment.

**Distinguish clearly:**

- **Digest:** identified artifact content; not inherently safe.
- **Signature:** a party certified the digest under a trust mechanism; does not prove zero bugs.
- **Provenance:** claims about build method, source, and environment; reliability depends on builder/attestation validation.
- **Scan result:** CVE state known to tool/DB at a point in time; does not guarantee freedom from future disclosures.

Pipelines must never declare `COMPLIANT` simply because an image has a signature without verifying the proper signer/identity.

### 12.5. When Must the Build Stage Also Be Scanned?

Stage separation trims final footprint yet retains distinct risks:

- A compromised compiler generates binaries mismatching source.
- A dependency installer runs malicious lifecycle scripts in CI.
- Build tools write secrets into logs/caches.
- Builder base CVEs allow escaping build worker isolation.

Therefore, **do not neglect builder security**. Pipelines can scan builder images/dependencies, harden runners, pin toolchains, and restrict networks while evaluating **final runtime artifact** CVE policies separately. Do not merge both into one flat CVE list that confuses owners about where to remediate.

### 12.6. Continuous Rebuild and Vulnerability Response

A release signed yesterday can become vulnerable to a CVE published today. Workflows should:

1. Track new CVEs across builders, language dependencies, final bases, and host runtimes.
2. Query SBOMs and deployed digests.
3. Assess impact conditions and vendor/distro patches.
4. Bump dependency/base digests and rebuild via pipeline.
5. Re-run tests/scans/signing, roll out canary, monitor SLOs.
6. Verify nodes/Pods run the new digest, documenting exceptions if temporarily unpatchable.

**Never patch live Pods using `apt upgrade`/`npm install`** as a permanent fix. That breaks image/digest reproducibility and reverts on container restart.

## 13. Designing CI/CD Pipelines with Separated Gates

### 13.1. Recommended Flow

```mermaid
flowchart TD
  A["Source review + lockfiles + approved base digests"]
  B["Isolated CI builder"]
  C["Build stage + test stage"]
  D["Final runtime target"]
  E["Runtime integration tests"]
  F["SBOM + CVE + secret/policy scan"]
  G{"Gates PASS?"}
  H["Do not release, retain diagnostic evidence"]
  I["Sign final digest + provenance"]
  J["Push/promote artifact by digest"]
  K["Admission + canary + runtime monitoring"]
  A --> B --> C --> D --> E --> F --> G
  G -->|"No"| H
  G -->|"Yes"| I --> J --> K
```

In practice, steps may run concurrently, but results must bind to the **exact same source/build inputs/final digest**. Scanning `:latest` after a build job already overwrote it with another digest risks scanning the wrong artifact.

### 13.2. Recommended Gates

| Gate | PASS When | FAIL/Review When |
|---|---|---|
| Source/manifest | Reviewed code, lockfiles, and approved base sources | Unlocked dependencies, unverified builder sources |
| Test stage | `go test` and `go vet` report PASS for exact commit | Stage skipped or tests disabled via config |
| Stage graph | Final target depends on tested artifact or explicit CI gate | `tests` stage exists outside the build path |
| Artifact identity | Digest and OS/arch match target deployment | Wrong ABI/arch binary, drifting image tag |
| Runtime test | HTTP, SIGTERM, TLS/DNS if needed, non-root, clean startup | Missing loader/CA/user/permissions |
| Image policy | No secret/layer leaks; unneeded packages/compilers excluded | Build cache/source copied into final |
| SBOM | Build and final data captured with known coverage gaps | Critical binaries/deps unrecognized |
| CVE | Findings triaged per policy with approved exceptions if needed | Threshold-exceeding CVEs unhandled |
| Signing | Final digest verified by authorized signer | Missing or mismatched signature/identity/provenance |
| Deployment | Admission passes, canary meets SLO and security checks | CrashLoopBackOff or runtime base regression |

### 13.3. Example Command Sequence in Lab VM (No Push)

```bash
# Run as an authorized user on an approved Docker engine.
set -eu

docker build --target tests -t secure-lab:tests .
docker build --target release-scratch -t secure-lab:scratch .

# This is the target intended to run/deploy:
docker image inspect secure-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} {{.Config.User}}'

docker run --rm \
  --network=none \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  secure-lab:scratch
```

**Limitation explained:** `--network=none` still lets the HTTP server start/listen inside its isolated namespace, without host port mappings. This command mainly tests launching with runtime security options; an HTTP smoke test **must use** the loopback port publish from section 4. `docker run` keeps running until stopped; CI requires timeouts/cleanup or terminating commands.

Production pipelines need test harnesses with explicit timeouts, exit-code handling, cleanup, and permissions rather than copying lab commands that could hang indefinitely.

### 13.4. Who Holds Permission to Push Release Images?

Differentiate:

- **PR/test workers:** build/test untrusted code; lack production registry push or signing keys.
- **Trusted release workers:** accept only reviewed/gated source/commits/artifacts; hold short-lived, least-privilege release identities.
- **Registry:** repo/path RBAC, retention, immutable tags where appropriate, auditing, and digest verification.
- **Deployment controllers:** consume only policy-approved digests/signatures; never blindly trust any image tagged `prod`.

With shared build caches, PR jobs must never overwrite caches consumed by trusted releases that produce signed artifacts. Prefer ephemeral runners and trust-tiered cache partitions.

### 13.5. Never Publish Intermediate Build Stages

Common error:

```bash
# This is a builder/test image containing SDK and source, not runtime.
docker build --target tests -t registry.example.com/app:prod .
```

If an operator pushes `:prod` built from `tests`, a multi-stage Dockerfile **cannot save an incorrectly published artifact**. Name targets/CI steps clearly and validate via scripts/policies:

- Only the release stage is permitted to push.
- Image config/entrypoint/user and SBOM match runtime expectations.
- Digest is signed/attested after the final build.
- Registry admission/deployment rejects artifacts lacking proper provenance.

### 13.6. Vulnerability Thresholds vs. Availability

Blocking releases on “strictly zero CVEs” can be unrealistic, especially regarding build tools and distro backports. Risk policies should evaluate:

- Severity, exploitability, actual exposure, and confirmed advisories.
- Whether a supported patch/fixed package exists.
- Whether the workload executes the affected code path.
- Available mitigations and exception owner/expiration.
- Whether updating breaks ABI, TLS, timezones, or volume permissions.

**Never treat lowering CVE counts by stripping package DBs as an achievement.** A strong pipeline detects real risk accurately, patches cleanly, and keeps services operating securely.

## 14. Kubernetes: Deploying the Final Image Properly

### 14.1. Dockerfiles Do Not Replace Kubernetes Pod Security

`USER 65532:65532` in the image is the **image configuration default**. Kubernetes further enforces `securityContext.runAsUser`/`runAsNonRoot` and additional constraints. Least privilege works only when the image, Pod spec, volume ownership, and runtime align.

### 14.2. Example Deployment for `release-scratch`

**Illustrative manifest; do not deploy verbatim**: registry/digest are placeholders, namespace `secure-lab` may not exist, and cluster policies may differ.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-multistage-api
  namespace: secure-lab
  labels:
    app: secure-multistage-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: secure-multistage-api
  template:
    metadata:
      labels:
        app: secure-multistage-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/lab/secure-api@sha256:REPLACE_WITH_VETTED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
```

These controls do not come “for free” from multi-stage builds:

- `runAsNonRoot` ensures the workload is configured not to run as UID 0.
- `allowPrivilegeEscalation: false` restricts gaining extra privileges via exec.
- `capabilities.drop: ["ALL"]` removes unneeded Linux capabilities.
- `readOnlyRootFilesystem: true` keeps rootfs read-only; real apps needing temp data mount dedicated volumes.
- `seccompProfile: RuntimeDefault` applies the node runtime's profile; does not replace kernel patching.
- Probes use HTTP, **independent of shell/curl in the image**.
- `automountServiceAccountToken: false` suits apps not calling the Kubernetes API.
- Image uses a **verified digest**, not just a tag.

**Note:** PSS Restricted includes additional requirements varying by version/platform; this sample manifest does not certify compliance with every corporate policy.

### 14.3. When Runtime Needs Write Access to `/tmp`

Example supplementary fragment:

```yaml
# Merge into a real manifest's Pod spec; avoid duplicate spec/containers keys.
spec:
  volumes:
    - name: temporary-data
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
  containers:
    - name: api
      volumeMounts:
        - name: temporary-data
          mountPath: /tmp
```

The sample app has no need to write to `/tmp`; this fragment is for real apps needing temporary files. `emptyDir.medium: Memory` counts toward memory limits and does not persist across Pod replacements.

### 14.4. Verifying Node/Runtime Runs the Right Artifact

```bash
# Read-only on an authorized LAB cluster.
kubectl get deployment secure-multistage-api -n secure-lab -o yaml
kubectl get pods -n secure-lab -o wide
kubectl describe pod POD_NAME -n secure-lab
kubectl get pod POD_NAME -n secure-lab -o yaml
kubectl logs POD_NAME -n secure-lab -c api
```

Check:

1. Does `spec.containers[].image` contain the approved digest?
2. Which actual artifact does `status.containerStatuses[].imageID` report?
3. Are Pods running on `linux/amd64` or `arm64` matching the image?
4. Do readiness/liveness/startup probes execute and reflect health?
5. Do kubelet/CRI/runtime enforce seccomp/user/group/volume mounts as expected?
6. Are there CA/DNS/timezone or UID ownership errors appearing only in cluster?
7. Did admission check signature/source/provenance?

A `Running` Pod does not prove the image is signed, has an SBOM, or is CVE-free. Reconcile pipeline and runtime evidence.

### 14.5. Canary and Rollback by Digest

When migrating from a single-stage image to a multi-stage image:

- Run both versions on staging/canary; compare error rates/latency, shutdowns, TLS/DNS, storage, and startup.
- Maintain sufficient replicas/PDBs; observe Pod rescheduling and readiness.
- Roll back to the prior digest **if approved and compatible**; evaluate CVE risk if the older digest has vulnerabilities.
- Update IaC, registry references, and deployment manifests with the new digest; avoid rolling out floating tags.
- Never patch live containers by installing packages or manually copying binaries as a long-term fix.

## 15. Troubleshooting: Which Stage Failed and Why?

### 15.1. Start from the Dependency Graph, Not Assumptions

When a build or runtime fails, classify first:

1. **Source/context:** source files omitted from build, excluded by `.dockerignore`, or wrong `COPY` path.
2. **Build dependency:** mismatched package/compiler/version/toolchain, missing network/registry access, or integrity failure.
3. **Test stage:** failing tests, skipped tests, broken cache/trust boundary, or platform-specific tests.
4. **Artifact:** missing file, non-executable, wrong architecture/ABI, or unhandled dynamic dependencies.
5. **Runtime filesystem:** missing CA, timezone, interpreter, config, user DB, or writable path.
6. **Deployment/runtime policy:** UID/GID, seccomp, LSM, capabilities, port, cgroups, NetworkPolicy, service account.
7. **Supply chain/registry:** nonexistent digest, signature/provenance mismatch, registry authentication.

Never fix build failures by making runtime `--privileged` or switching to `USER root`. Identify the **failing phase** first.

### 15.2. Common Failure Matrix

| Symptom | Possible Cause | Controlled Check |
|---|---|---|
| `COPY --from=build ...: not found` | Wrong stage name, source path, or build output name | Check `WORKDIR`, builder output artifact path, stage name |
| `failed to compute cache key` | Missing file/context or excluded by `.dockerignore`; remote source error | Check `COPY` inputs and ignore patterns |
| `unknown stage/target` | Wrong `AS` or `--target` | Inspect stage names in Dockerfile and builder support |
| Test stage skipped during release build | Release references builder directly; tests outside dependency graph | Check `COPY --from` graph and CI gates |
| Build stage passes, runtime crashes | Missing loader/ABI/CA/user DB/runtime libs | Inspect builder artifact, final image logs/inspect |
| `exec /server: no such file or directory` | Missing file or missing ELF interpreter | `readelf -l`, `COPY` path, target ABI |
| `exec format error` | Cross-build wrong `GOARCH`/image platform | ELF header, image manifest, node architecture |
| `permission denied` on exec | Missing execute bit, `noexec` mount, owner, LSM | Image file mode/permissions, runtime logs |
| `/bin/sh: not found` | Shell-form `RUN`/`CMD`/`ENTRYPOINT` on `scratch`/distroless | Use exec-form entrypoint; run build commands in builder |
| `npm ci` differs between build and runtime | Native modules, lockfile, env, libc/ABI differences | Compare toolchain, packages, OS base, app deps |
| Python venv fails module imports | Interpreter path/ABI, native libs, wheels mismatch runtime | Match Python stream/distro and test imports |
| Java JAR fails to start | Final image lacks JRE/modules or wrong app path | JRE availability, image files, Java runtime logs |
| HTTPS cert errors | Missing CA or private CA, hostname/clock/proxy | Test TLS code paths; do not disable verification |
| `user unknown` / empty `HOME` | App expects user DB/home while runtime sets numeric UID only | Supply minimal metadata/writable dir |
| `mkdir /tmp: read-only file system` | Read-only runtime rootfs lacking volume/tmpfs | Identify write paths, provide small scoped mount |
| Image has CVEs despite multi-stage | Runtime base/app deps still vulnerable; scanner scope differs | Inspect build/final SBOMs and advisories |
| Container starts, probes fail | App bound wrong address/port, HTTP path, or network policy | Check logs, probe spec, curl from authorized location |
| CI pushes builder image by mistake | `--target tests` and prod tag not isolated | Check release job, image config, registry provenance |

### 15.3. Reading Dynamic Loader Errors

Hypothetical example:

```text
/server: ELF 64-bit LSB executable, dynamically linked
INTERP: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

If the final stage is `FROM scratch` and copies only the executable, that loader and those libraries will be absent unless deliberately supplied.

What to do:

1. Analyze ELF in the builder using `readelf`/`objdump`.
2. Check ABI/architecture of the runtime base.
3. Use a runtime image providing the exact libraries, or bundle inventoried dependencies without blindly copying all of `/lib`.
4. Test `libcrypto`/DNS paths if the app uses them.
5. Rebuild/re-scan the final image and retain evidence.

### 15.4. Logs and Image Inspect Without a Shell

```bash
# Docker lab VM, observation only.
docker ps -a --filter name=secure-multistage-demo
docker logs secure-multistage-demo
docker inspect secure-multistage-demo \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker image inspect secure-lab:scratch \
  --format '{{.Config.User}} {{json .Config.Entrypoint}}'
```

`docker inspect` checks config and runtime status; it does not prove seccomp/AppArmor blocked every unintended action. In production, rely on metrics, traces, and proper audits.

If shell debugging is needed:

- Reproduce in staging using a **separate debug target** with matching artifact and ABI.
- Or use Kubernetes ephemeral debug containers under approved RBAC/auditing.
- Never add `bash`, `curl`, or `privileged: true` to production images for convenience.

### 15.5. Why Does a Final Image Run Without a Compiler?

Because the compiler ran **before release**, producing an artifact bundling the needed code/runtime. The runtime image needs no compiler if no compilation occurs at runtime. However, if an app relies on JIT (JVM, JavaScript engine) or runtime native code generation, **the runtime must contain the components required for that capability**. “No compiler” is not an absolute rule for all apps.

### 15.6. Do Not Rely on Image Size Reports for Root-Cause Analysis

Image size shifts can stem from compression, layer sharing, binary debug symbols, base digests, or dependencies—none of which reveal:

- Whether CVEs are patched.
- Whether registry tokens leaked in cache.
- Whether the app uses the right dynamic loader.
- Which digest Kubernetes is running.
- Whether non-root/securityContext is properly enforced.

Always ground root cause in **artifact contents, manifests, runtime state, package advisories, and test results**.

## 16. Real-World Scenarios: Catching Mistakes After Adopting Multi-Stage Builds

### Scenario A — Creating a `tests` Stage That Release Never Depends On

A team writes `FROM build AS tests` and `RUN go test`, yet final uses `COPY --from=build`. A developer intentionally fails a test, and CI still builds the final image successfully.

**Cause:** `tests` is outside the release target's dependency graph; BuildKit skips unneeded stages.

**Fix:** use `COPY --from=tests` or configure CI with an explicit fail-closed test job before pushing. Test a negative case **in lab** to verify the gate: adjust a unit test expectation (not running exploits) and confirm release fails.

**Lesson:** Having tests **in the file** differs from **enforcing them in the pipeline**.

### Scenario B — Compiler Disappears, Yet Secret Leaks Anyway

A multi-stage build excludes the compiler from final. A token passed via `--build-arg` was used in `RUN`; scanning the final image finds no token. However, CI logs or a remote cache exporter preserved the sensitive value/metadata.

**Cause:** secret exposure happened in the build process, not necessarily in the final filesystem.

**Fix:** revoke/rotate the token per procedure, audit logs/caches/attestations and access permissions, migrate to BuildKit secret mounts or scoped identities, and never echo tokens or pass them via build args. Never infer safety solely from `docker run` on final.

### Scenario C — Python Runtime Lacks a Shared Library

The builder installs a Python package with a C extension and binary wheel linked to `libpq`/`libssl`, copying `/opt/venv` to a slim runtime lacking those libraries.

**Symptom:** import error or `shared object file` error on startup.

**Fix:** identify native requirements via build metadata/ELF, install matching **runtime libs** from approved package sources or pick an ABI-compatible runtime base. Test imports/integration on the final image; never copy entire package manager caches or developer toolchains.

### Scenario D — Switching to `scratch` Breaks HTTPS

A static Go app starts and serves healthz fine, yet fails certificate verification when calling an internal HTTPS API.

**Possible causes:** missing CA trust store, private CA, invalid hostname/chain, clock, proxy, or DNS. Inbound HTTP status cannot verify outbound TLS.

**Fix:** bundle/place a trusted trust store, verify the path the library reads, and test valid TLS plus negative certificate cases. **Never use `InsecureSkipVerify`** in production.

### Scenario E — No Shell Causes Healthcheck to Always Fail

The release Dockerfile switched to distroless, while an old healthcheck used `CMD-SHELL curl -fsS http://localhost:8080/healthz`.

**Cause:** the runtime image lacks `/bin/sh` or `curl`; this error does not mean the server crashed.

**Fix:** use Kubernetes HTTP readiness/liveness/startup probes or an app-provided health subcommand where suitable. Never restore a shell to final just for a shell-dependent healthcheck.

### Scenario F — Build Cache Masks Unnoticed Dependency Drift

CI pins the Dockerfile base tag without pinning dependency lockfiles; an earlier passing build reused cache while an uncached rebuild pulled newer dependencies from a mirror. Two builds produced different artifacts for unclear reasons.

**Fix:** govern lockfiles/checksums/sources, pin base digests and toolchains, record build inputs/provenance, control cache invalidation, and measure reproducibility. Do not rely solely on `--no-cache` to solve supply chain issues.

### Scenario G — Team Accidentally Pushes `build` Stage

A CI job runs `docker build --target build -t registry.example.com/app:prod`. The registry receives the Go SDK, source, and toolchain instead of the runtime binary target.

**Fix:** name release targets explicitly, validate entrypoint/user/packages prior to push, sign/attest final artifacts by digest, and block unverified/unprovenanced images at deploy time. Audit source/cache/secrets in the mistakenly released intermediate image.

### Scenario H — Tiny `scratch` Image Reports “0 CVEs”

The scanner only checks OS package databases. The static Go binary embeds a vulnerable dependency that goes undetected.

**Fix:** generate SBOMs from the build dependency graph, run scanners supporting Go binary modules, cross-check CVEs/advisories, and update dependencies/toolchains. Never mistake “hiding scanner telemetry” for “reducing CVE counts.”

### Scenario I — `USER` Placed Only in Builder

A reviewer sees `USER 10001` in the builder and approves. The final stage uses `FROM debian:...` without `USER`, so the process runs as root.

**Fix:** set `USER` directly in the final target and verify image `Config.User` plus actual runtime. Enforce CI policies blocking root release images absent approved exceptions.

### Scenario J — Multi-Arch CI Builds Binary Mismatching Image Index

Buildx pushes an image index for `amd64` and `arm64`, yet the compile step hardcodes `GOARCH=amd64`. ARM Pods pull an image labeled right for their platform holding an incompatible executable.

**Fix:** scope `ARG TARGETOS`/`ARG TARGETARCH` properly, inspect binary ELF headers, and run smoke tests on every target platform. Verify per-platform manifests and digests during signing/scanning.

### Scenario K — Artifact Built from Untrusted Source with Signing Key Present

A release runner runs `RUN npm ci` from an external PR while holding signing credentials and registry push tokens.

**Risk:** dependency install scripts or contributor code can access build process privileges/credentials, even though the final image excludes the compiler.

**Fix:** isolate untrusted PR runners ephemerally without signing keys; promote only verified artifacts/commits into the release trust domain with short-lived credentials and segregated caches. Multi-stage Dockerfiles do not replace CI authorization boundaries.

### Scenario L — Minimal Image Works Locally but Hits CrashLoopBackOff on Kubernetes

Locally the app ran as root with a writable filesystem. On Kubernetes, Pod Security Restricted enforces non-root and read-only rootfs, while the app tries writing `/var/log/app.log` or creating sockets in `/run`.

**Fix:** direct logs to stdout, mount small `emptyDir`/`tmpfs` at required write paths, set matching owner/GID, and update tests to mirror production security contexts. Never relax Pod policy just to “make the image run.”

## 17. Exercises and Self-Assessment Labs

### Exercise 1 — Draw the Stage Dependency Graph

Given the Dockerfile:

```dockerfile
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS unit-tests
RUN go test ./...

FROM build AS audit
RUN go vet ./...

FROM scratch AS release
COPY --from=unit-tests /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

**Tasks:**

1. Draw the graph of `build`, `unit-tests`, `audit`, `release`.
2. When building `--target release`, which stages are guaranteed to be in the dependency graph?
3. Is `audit` guaranteed to run? Why or why not?
4. Propose Dockerfile or CI changes so both unit tests and static analysis act as gates.
5. If `go vet` fails, demonstrate how release is blocked.

**Hint:** `release` copies from `unit-tests` and does not reference `audit`. You can chain a combined check stage or run `--target audit` as a separate gate job.

### Exercise 2 — Convert Single-Stage to Multi-Stage

**Intentionally insecure** Dockerfile for analysis only:

```dockerfile
FROM golang:1.25-bookworm
WORKDIR /app
COPY . .
RUN go mod download
RUN go test ./...
RUN go build -o server ./cmd/server
EXPOSE 80
CMD ["./server"]
```

**Tasks:**

- Separate `build`, `tests`, and `release`.
- Select static binary or matching runtime base based on `CGO` and dependencies.
- Copy only the executable and mandatory runtime files.
- Set a numeric non-root `USER` and unprivileged port.
- Exclude compiler, source/test files, and build caches from final.
- Explain why the test stage **must lie inside the dependency graph or CI gate**.
- List at least three things multi-stage **does not protect against**.

**Hint:** compare final `docker image inspect`, files/metadata, test evidence, and runtime security still required in Docker/Kubernetes.

### Exercise 3 — Review Build Secrets

Two hypothetical approaches:

```dockerfile
# Approach A — unsafe for secrets:
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" \
    https://packages.example.invalid/artifact -o /tmp/artifact

# Approach B — controlled secret mount:
RUN --mount=type=secret,id=build_token,required=true \
    /usr/local/bin/fetch-reviewed-artifact \
    --token-file /run/secrets/build_token
```

**Tasks:**

1. Compare risks across logs, history, cache, provenance, and runtime layers.
2. Explain why Approach B is **insufficient** if the script intentionally writes the secret to output.
3. Scope credential permissions and TTL.
4. Propose checks verifying final artifacts and CI logs do not leak the token.
5. If the token leaked into a remote cache, what are the response steps?

**Hint:** Secret mounts prevent tokens from becoming layers directly, but build scripts can still read the token during execution; runners and code must be trusted.

### Exercise 4 — Catch Overly Broad `COPY --from`

Builder layout:

```text
/src/
├── app/
├── tests/
├── .env
├── .git/
├── node_modules/
└── dist/
    └── server.js
```

Final stage reads:

```dockerfile
FROM node:24-bookworm-slim
COPY --from=build /src /app
CMD ["node", "/app/dist/server.js"]
```

**Tasks:** identify files that should not transfer; rewrite `COPY` instructions copying only `dist`, `package.json`, and vetted production dependencies. Add a suitable `.dockerignore`.

**Follow-up question:** If `.env` reached a remote builder without being copied into the final image, what risk persists?

### Exercise 5 — Go Lab with Two Final Targets

Using the source and Dockerfile from section 4 on an **authorized lab VM**:

1. Build `--target tests` and record test status.
2. Build `release-scratch` and `release-distroless`.
3. Run each sequentially on `127.0.0.1:18080`, testing `/healthz` and `/`.
4. Inspect `docker image inspect` user, architecture, entrypoint, and size.
5. Check `docker history` and reviewable configuration fields.
6. Verify containers run with `--read-only`, drop ALL capabilities, no-new-privileges.
7. Clean up only the lab containers without deleting images/volumes belonging to other applications.

**Evidence to submit:** executed commands, builder/OS versions, image digests (if any), test results, HTTP responses, image configs, and conclusions noting what was/was not verified.

**Note:** Do not run exploits, disable seccomp, open public ports, or use production secrets.

### Exercise 6 — Diagnose ELF Loader Failure

Given hypothetical output:

```text
ELF interpreter: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

Questions:

1. Why might `FROM scratch` + `COPY /server` fail to run?
2. When should you pick distroless `base`/`cc` or a runtime-only Debian image?
3. Which transitive libs, architecture, and ABI must be checked?
4. Why is `COPY /usr/lib /usr/lib` not a reliable default fix?
5. If the binary loads a `dlopen` plugin only at midnight, are startup tests sufficient?

**Hint:** Verify dynamic loaders/shared libraries and **business execution paths**, not merely the presence of `/server`.

### Exercise 7 — Compare Two Runtime Artifacts

Suppose:

- **A:** Large build image holding compiler and package manager, non-root app.
- **B:** `scratch` holding a static binary, yet runtime grants `privileged` and mounts host Docker socket.

**Tasks:** separate Dockerfile factors from runtime policy factors. Is Image B “safer” simply because it is smaller? Which risk should be fixed first?

**Hint:** Granting privileged/host socket is a critical risk unmitigated by a minimal image; non-root Image A still needs multi-stage separation to trim unnecessary components.

### Exercise 8 — Threat Model for PR-Driven CI Builds

A pipeline builds unreviewed code using a multi-stage Dockerfile and shares a registry cache with releases. Design:

1. Classification of source permissions and steps able to run `RUN`/dependency scripts.
2. Separation of PR runners from trusted release/signing.
3. Which secrets each trust domain receives.
4. Cache partitioning and read/write permissions.
5. How verified artifacts/sources cross into release.
6. Verifying image signatures by final digest rather than builder tag.
7. Handling detected build cache poisoning or credential leaks.

**Hint:** Container build stages are not strong enough sandboxes for all untrusted code; consider host/kernel/runner isolation.

### Exercise 9 — Node.js and Native Modules

A team has a TypeScript app using `bcrypt` or a native addon. Builder uses Debian/glibc, runtime switches to Alpine/musl; the app crashes over shared libraries/ABI.

**Tasks:** explain why stage separation does not guarantee compatibility and how to choose a runtime base. Write import/native code path tests on the final image, adding architecture-specific tests.

**Hint:** Matching Node.js major versions is insufficient if libc/native extensions differ.

### Exercise 10 — Builder vs. Runtime SBOM and CVEs

Given hypothetical results:

| Component | Builder Scan | Final Scan |
|---|---|---|
| Compiler/SDK packages | Present, some CVEs | No matching packages |
| Go modules linked into binary | Known to build tool | Final scanner misses parts |
| CA certificates | Present | Present in `scratch` target |
| Host kernel | Out of image scope | Out of image scope |

**Tasks:** design a report layout that avoids collapsing findings into one number; separate build integrity impact, runtime exploitability, and host security. List additional SBOM/metadata sources required.

**Hint:** Never classify all builder CVEs as runtime image CVEs, nor ignore builder compromise risk.

### Exercise 11 — Kubernetes Release Review

A Pod runs a final-stage digest:

- Has `runAsNonRoot`.
- Lacks `readOnlyRootFilesystem`.
- Uses `hostNetwork: true` and mounts a rootful Docker socket.
- Image is signed and shell-less.

**Tasks:** categorize risks across image, runtime, host, and supply chain. Propose policy fixes; explain why signatures and lacking a shell cannot compensate for mounting the host socket.

### Exercise 12 — Designing Gates and Rollbacks

Build a table:

| Gate | Input | PASS Condition | Evidence | Action on FAIL |
|---|---|---|---|---|
| Test stage | Source commit | ... | ... | ... |
| Artifact ABI | Binary and target platform | ... | ... | ... |
| Secret scan | Context/layers/logs | ... | ... | ... |
| CVE/SBOM | Final digest | ... | ... | ... |
| Signature/provenance | Final digest | ... | ... | ... |
| Runtime security | Pod/OCI config | ... | ... | ... |
| Canary/SLO | New workload | ... | ... | ... |

Also design rollout halt thresholds and a rollback plan to an approved digest, accounting for cases where the old digest carries CVEs needing mitigation.

### Exercise 13 — Diagnosing a Skipped Stage

A developer checks build logs for target `release` and sees **no line `RUN go vet`**, yet the release succeeded. Propose at least three hypotheses:

- `go vet` sits in a stage outside the dependency graph.
- BuildKit reused a valid cache for that stage.
- CI actually built a different Dockerfile/target than what the reviewer inspected.

For each hypothesis, specify a non-disruptive verification check. Distinguish “line not seen executing” from “test ineffective”—they are not strictly equivalent when caching applies.

### Exercise 14 — Conditional Optimization Over Blind Optimization

A company mandates “every image must be under 10 MB.” You own a Java app using PDF/font rendering, HTTPS, and timezones. Critique this target:

1. Which runtime is actually required?
2. Which CA, font, locale, and tzdata files may be required?
3. Under what conditions can `jlink` or distroless Java be used?
4. Which functional tests must execute against the final image?
5. What metrics are better than a single MB threshold?

**Hint:** The goal is **correct functionality, minimal unneeded surface, and timely patching**, not shrinking images until business dependencies break.

## 18. Pre-Release Dockerfile and Pipeline Review Checklist

### 18.1. Stage Design

- [ ] Dockerfile uses explicitly named stages rather than fragile numeric indexes.
- [ ] Builder holds compilers/SDKs/test tools; runtime contains no unneeded tooling.
- [ ] Final stage copies only inventoried artifacts/configs/data.
- [ ] No `COPY --from=build /` or wholesale copying of directories holding secrets/cache.
- [ ] `tests` or static analysis stages genuinely lie in the release dependency graph **or** run as fail-closed CI gates.
- [ ] CI specifies the exact final stage via `--target`; builder/test images cannot be pushed accidentally.
- [ ] Final `ENTRYPOINT`/`CMD` uses exec-form where appropriate, requiring no shell in shell-less images.
- [ ] SIGTERM, graceful shutdown, and PID 1 behavior tested.
- [ ] Runtime base or `scratch` satisfies ABI, dynamic loader, libraries, and data files.
- [ ] CA, DNS, timezone, user database, and temporary files addressed per **need**.

### 18.2. Source, Dependencies, and BuildKit

- [ ] Source commits, dependency locks, and checksums/integrity governed.
- [ ] Builder/runtime bases come from approved sources pinned by real digests.
- [ ] Schedule exists to advance digests and rebuild on CVEs rather than staying frozen forever.
- [ ] Build context/`.dockerignore` excludes secrets and unneeded files.
- [ ] No tokens passed via `ARG`/`ENV` or printed in logs.
- [ ] Scoped BuildKit secret mounts/SSH forwarding used when builds genuinely require credentials.
- [ ] Build scripts accessing secrets reviewed; mounts are not assumed to block exfiltration by untrusted scripts.
- [ ] Caches governed by authorization, retention, and trust-tier partitioning.
- [ ] No intermediate caches holding sensitive data exported to public registries.
- [ ] CI runners executing PR/untrusted code lack signing/production credentials.
- [ ] Build tools/SDKs/runners remain patched and audited despite omission from the final image.

### 18.3. Artifact and Runtime Security

- [ ] Final image defines an unprivileged `USER` per policy, verified in image config and runtime.
- [ ] Volume/file owners and modes allow app operation without root.
- [ ] Container runs with `capabilities.drop: ["ALL"]` and `allowPrivilegeEscalation: false` where appropriate.
- [ ] `seccompProfile: RuntimeDefault` and LSM enforced per node policy.
- [ ] Read-only root filesystem; writable mounts restricted to specific paths and sizes.
- [ ] No host Docker/CRI socket mounts, sensitive host filesystems, or default privileged mode.
- [ ] Resource limits (cgroups/PIDs/storage) verified, not merely declared.
- [ ] HTTP/health endpoints/probes independent of shells/curl removed from the runtime image.
- [ ] App logs/metrics/traces support debugging without modifying production images.
- [ ] NetworkPolicy, service auth, and Secrets/Workload Identity remain enforced alongside multi-stage design.

### 18.4. Supply-Chain Security Evidence

- [ ] SBOMs exist for build dependencies and final artifacts with documented scanner coverage.
- [ ] Scanners inspect static binaries/language modules where applicable.
- [ ] CVEs evaluated by version/advisory/distro backport/impact path.
- [ ] Owners and expirations assigned to all notable exceptions.
- [ ] No secrets in final layers/config/history; logs/caches/attestations reviewed for risk.
- [ ] Final image digest signed with policy-compliant provenance.
- [ ] Deployment/admission validates exact artifact and signer.
- [ ] Continuous rescanning active as new CVEs emerge.
- [ ] Independent inventory/patching covers host kernel, OCI/CRI runtime, CNI/CSI.

### 18.5. Operations and Recovery

- [ ] Tested on target platforms/OS/arch, including native dependency code paths.
- [ ] Inbound HTTP, outbound TLS/DNS, timezone, and file permissions tested per business need.
- [ ] Staging/canary, SLOs, halt thresholds, and digest-based rollback ready.
- [ ] Debug targets segregated from production so they cannot be published accidentally.
- [ ] Release approver, scan results, SBOM, image digest, source commit, and timestamp recorded.
- [ ] Runbooks exist for operating shell-less images that cannot install packages live.
- [ ] No live patching of running containers via package managers bypassing Dockerfile/CI.

## 19. Frequently Asked Questions

**1. Does a multi-stage build make the Docker daemon run rootless?**  
No. Multi-stage is an image packaging pattern. Rootless Docker Engine, rootless Podman, Kubernetes user namespaces, and `runAsNonRoot` are separate mechanisms needing independent setup/verification.

**2. If the builder has a CVE, does the final image inherit it?**  
Not automatically. If the package stays only in the builder and is never copied/linked into the final artifact, it may be absent from the runtime filesystem. Yet builder CVEs can compromise **build process integrity**, requiring evaluation of exploit paths and asset types.

**3. Does `FROM scratch` mean zero CVEs?**  
No. Static binaries can embed vulnerable dependencies; host kernels and runtimes carry their own CVEs. Fewer scanner findings may reflect missing package DBs or missing executable inspection.

**4. Does `COPY --from=tests` guarantee tests re-run every single build?**  
The tests stage is a dependency, so its output must be produced or served from cache deemed valid by the builder. A cache hit does not re-execute the test command. CI must record test evidence, protect caches, and bind source/inputs to the final digest.

**5. Can I pass `ARG TOKEN` and delete `TOKEN` in the final stage?**  
No. Build args are not secret channels and may leak into metadata/logs/caches/provenance. Use scoped secret mounts/identities, govern build code, and audit leak vectors.

**6. What happens if the final stage sets `USER 65532` without `/etc/passwd`?**  
Many Linux runtimes still launch processes under numeric UID/GID. However, apps performing username/home lookups may need a minimal user database. Check actual app requirements and test.

**7. Why does `scratch` report file-not-found when the Dockerfile copied the executable?**  
It may lack the ELF-declared dynamic loader, have the wrong path, or have wrong permissions. Check `readelf`/image filesystem/target arch; never assume a binary is static.

**8. Is Alpine always safer than Debian simply because it is smaller?**  
No. Evaluate musl/glibc compatibility, patch cadence, dependencies, attack surface, scanner coverage, and workload needs. A smaller base might lack native libraries or complicate debugging without reducing real risk.

**9. Does distroless replace Kubernetes Pod Security Standards?**  
No. Distroless mainly restricts runtime image contents; PSS/RBAC/seccomp/capabilities/network/volume policies restrict runtime privileges.

**10. If an app needs `/tmp`, should I drop read-only rootfs?**  
Not necessarily. Supply a scoped `tmpfs`/`emptyDir`/volume with proper ownership and size limits. Do not make the entire image writable just for small temp files.

**11. How do I debug a container without `sh`?**  
Use logs, metrics, traces, runtime inspection, staging debug images, or approved audited Kubernetes ephemeral containers. Never grant privileged/host access just to get a shell.

**12. Why do the final image and test stage from the same Dockerfile produce different scan results?**  
They are distinct artifacts: the test stage holds SDKs/dev dependencies, whereas the final stage uses a different runtime base and selectively copied files. Manage SBOM/findings per **artifact and risk scope**.

**13. After pinning digests, do I still need to rebuild when source hasn't changed?**  
Yes. Security advisories emerge after release. Update compilers/bases/dependencies, rebuild, rescan, sign the new digest, and roll out as needed.

**14. With an image signature present, are scans or tests still needed?**  
Yes. Signatures validate signer/digest authenticity per trust policy—not code correctness or freedom from CVEs.

**15. How small should I optimize an image?**  
Strip **unneeded** components without breaking ABI, TLS trust, timezones, observability, data access, or patch lifecycle. Measure pull times, cold starts, memory, SLOs, and CVE responsiveness—not just megabytes.

## 20. References

- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `FROM ... AS`, `COPY --from`, `--target`, and splitting stages.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `WORKDIR`, `ARG`, `ENV`, `USER`, `COPY`, `CMD`, `ENTRYPOINT`, and syntax.
- [Docker — BuildKit overview](https://docs.docker.com/build/buildkit/): dependency graph, build caching, and differences between BuildKit and legacy builder.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, and why build arguments must not hold credentials.
- [Docker — Cache optimization](https://docs.docker.com/build/cache/optimize/): cache mounts, instruction ordering, and cache reuse.
- [Docker — Cache backends](https://docs.docker.com/build/cache/backends/): cache exporters and managing shared scope/sources.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): base sources, build context, pinning, and image rebuilds.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): cross-platform builders and target architectures.
- [Docker — Dockerfile Build Checks](https://docs.docker.com/reference/build-checks/): static checks for Dockerfiles/builds.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image config, layers, manifests/indexes, and digests.
- [GoogleContainerTools — Distroless](https://github.com/GoogleContainerTools/distroless): runtime-only variants, nonroot, and debug images.
- [Go — cgo documentation](https://pkg.go.dev/cmd/cgo): linking Go with C and cross-build/static limits.
- [Go — testing package](https://pkg.go.dev/testing): unit tests and Go testing framework details.
- [Node.js — Docker Official Image](https://github.com/nodejs/docker-node): Node image variants and runtime ecosystem.
- [npm — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): CI dependency installation from lockfiles.
- [Python — venv](https://docs.python.org/3/library/venv.html): virtual environments and path layout.
- [SPDX — Specifications](https://spdx.dev/specifications/): SBOM data format.
- [CycloneDX — Standard](https://cyclonedx.org/): SBOM and supply-chain data.
- [Sigstore — Documentation](https://docs.sigstore.dev/): signing, verification, and artifact identity.
- [SLSA — Framework](https://slsa.dev/): provenance and supply-chain protection levels.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, read-only filesystem, and seccomp.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted requirements.
- [Kubernetes — Configure Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): HTTP liveness/readiness/startup probes.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): risks and controls for images, registries, runtimes, and hosts.

These documents are **references to verify against specific versions and platforms**. In actual deployments, consult exact Docker/BuildKit frontend, kernel, distro, language, runtime, Kubernetes, and corporate policies; never treat a tag example in this lesson as a guarantee of being current.

## Summary

**Multi-stage builds separate compilation and execution environments through clear boundaries between artifact-producing stages and the final runtime image.** Achieving a strong release takes more than multiple `FROM` lines: select exact artifacts with `COPY --from`, ensure tests act as real gates, govern build secrets/caches, use approved base digests, keep runtime minimal with valid dependencies, run least-privileged, emit SBOM/scan/provenance/signatures, and functionally test the exact image being deployed.

**Builder and runtime are distinct yet tightly coupled security scopes.** A compromised compiler can still yield malicious artifacts even when the compiler is absent from the final image; a tiny runtime image can still contain logic bugs, embedded CVEs, or be deployed with overly broad host socket/privileged permissions. Thus, multi-stage design must pair with **CI runner isolation, secret management, Kubernetes policies, host patching, monitoring, and incident response**.

The goal of DevSecOps is not the smallest image or shortest Dockerfile, but **a pipeline from source to runtime that is explainable, suitably reproducible, verifiable, patchable, and safely recoverable when failures occur**.
