# Putting only required libraries and files into the final image

When packaging an application with Docker, an image used to **compile** typically needs a compiler, package manager, headers, testing tools, and many source files. Yet a container running in a deployment environment needs only **the built program plus the libraries, certificates, and configuration required for execution**. Shipping the entire build environment to production makes the image larger than necessary, slows down uploads and downloads, and expands the attack surface.

**Multi-stage builds** solve this by using multiple `FROM` instructions in one Dockerfile, then **selectively pulling needed artifacts** from the build stage into the runtime stage with `COPY --from`. The core principle of this lesson is: *the final image must contain only the exact components required for the application to run safely, not everything that participated in creating the application*.

This is an essential skill in the **Multi-stage builds** chapter of the Docker module: combining knowledge of Docker Engine, images/layers, Dockerfiles, BuildKit, Buildx, volumes, networks, Compose, and supply chain security to build small, verifiable, operable images.

After this lesson, you can:

- Explain the boundary between **build stage**, **test stage**, and **runtime stage**.
- Distinguish files needed during building from files mandatory at runtime.
- Write `FROM ... AS ...`, `COPY --from=...`, `--target`, and examples for Go/Node.js applications.
- Verify that a small `scratch` image still carries the necessary binary and CA certificates when needed.
- Avoid errors involving missing shared libraries, CA certificates, timezones, directory permissions, or wrong-architecture binaries.
- Optimize BuildKit caching without leaking build caches, secrets, test artifacts, or build tools into the final image.
- Distinguish **keeping files out of the runtime image** from **protecting sensitive data across the entire build pipeline**.

## 1. What do multi-stage builds change?

A traditional Dockerfile may install build tools, copy source, compile, and run the app **inside a single stage**. Even if you later run `RUN rm` to delete the compiler or temporary files, data present in earlier layers can still contribute to image size and contents.

In a multi-stage Dockerfile, each `FROM` begins a stage. The final stage can start from a base image **completely different** from the compile stage:

~~~dockerfile
FROM golang:1.24-alpine AS build
# Compile and test in this stage.

FROM scratch AS runtime
# Copy only the binary and genuinely needed files.
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Flow diagram:

~~~mermaid
flowchart LR
    A["Source + build context"] --> B["Build stage: compiler, dependencies"]
    B --> C["Compiled artifact"]
    B --> D["Test stage: testing"]
    C --> E["Runtime stage: COPY artifacts only"]
    F["CA certs, runtime libs if needed"] --> E
    E --> G["Final image pushed to registry"]
~~~

**Key point:** when building the final image, Docker/BuildKit only needs to include components related to the **selected stage** in the exported artifact. Layers from the builder stage are not included by default in the runtime image's manifest/layers simply because they helped compile it. However, intermediate data can still persist in **builder cache**, logs, exported cache artifacts, or separately exported builds. Multi-stage builds are **not** a protection mechanism for secrets already introduced into the builder.

### 1.1. Moving between stages with COPY --from

Syntax:

~~~dockerfile
COPY --from=<stage-name> <source-path> <destination-path>
~~~

Example:

~~~dockerfile
FROM alpine:3.21 AS producer
RUN mkdir -p /out && printf 'hello\n' > /out/message.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=producer /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
~~~

In the runtime stage, only `message.txt` is copied from stage `producer`; not the entire filesystem of producer. Using `COPY --from=producer` is easier to read than stage indices (such as `--from=0`), because reordering stages does not break the named reference.

**Note:** `COPY --from` can also pull data from a specified external image, not only a stage in the Dockerfile. If you mistype a stage name, the builder may try interpreting that name as an image source depending on context. Use clear stage names and read logs carefully if unexpected image pulls appear.

### 1.2. Multi-stage does not mean fewer files at any cost

A small runtime image that **lacks runtime libraries, CA certificates, or valid config files** will fail to start or break when connecting to services. The goal is **minimal yet complete**, rather than deleting everything visible.

| Component group | Needed at runtime? | How to decide |
| --- | --- | --- |
| Compilers, headers, build tools, unit-test frameworks | Usually **no** | Keep in build/test stages |
| Source code used to build a binary | No if runtime only runs the binary | Do not copy to runtime unless actually needed |
| Built binary/JAR/static assets | **Yes** | Copy exact version and path |
| Runtime library or interpreter | **Yes**, if the artifact depends on it | Choose compatible runtime base, verify dependencies |
| CA certificate bundle | **May be needed** | If clients must verify TLS to external systems |
| Timezone database/locales | Depends on application | Add only when used by features |
| Non-secret configuration files | Depends | Copy selectively or supply via runtime config |
| Build secrets/tokens/SSH private keys | **No** | Use BuildKit secret/SSH mounts, never copy |
| Package manager cache directories | Usually **no** | Use BuildKit cache mounts, avoid copying to runtime |
| Test fixtures, coverage, benchmark outputs | Usually **no** | Serve testing only in a separate stage |
| Application logs and runtime-generated data | Do not bake as persistent data | Write to stdout/stderr, volumes, or proper storage |

## 2. Go hands-on lab: from source to a scratch image

This example uses a Go HTTP server relying only on the standard library. The build stage has the Go compiler; the runtime stage uses **`scratch`**, with no shell, package manager, or interpreter. To support future outbound HTTPS calls, the final image copies only the **CA certificate bundle**, without carrying the full Alpine environment into runtime.

Requirements: working Docker Engine/Buildx and network access to pull base images the first time. Directory:

~~~text
multistage-go-lab/
├── Dockerfile
├── go.mod
├── main.go
├── main_test.go
└── .dockerignore
~~~

### 2.1. Application source code

`go.mod`:

~~~go
module example.com/multistage-go-lab

go 1.24
~~~

`main.go`:

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        fmt.Fprintln(w, "ok")
    })
    return mux
}

func main() {
    server := &http.Server{
        Addr:              ":8080",
        Handler:           newHandler(),
        ReadHeaderTimeout: 5 * time.Second,
    }
    stop, cancelSignals := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer cancelSignals()

    shutdownDone := make(chan struct{})
    go func() {
        defer close(shutdownDone)
        <-stop.Done()
        ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
        defer cancel()
        if err := server.Shutdown(ctx); err != nil {
            log.Printf("Graceful shutdown error: %v", err)
            _ = server.Close()
        }
    }()

    log.Println("Listening on :8080")
    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Printf("HTTP server failed: %v", err)
        os.Exit(1)
    }
    if errors.Is(err, http.ErrServerClosed) {
        // ListenAndServe returns before all requests have drained.
        <-shutdownDone
    }
    log.Println("Server stopped")
}
~~~

`main_test.go`:

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    recorder := httptest.NewRecorder()
    newHandler().ServeHTTP(recorder, req)

    if recorder.Code != http.StatusOK {
        t.Fatalf("status=%d, want=%d", recorder.Code, http.StatusOK)
    }
    if !strings.Contains(recorder.Body.String(), "ok") {
        t.Fatalf("body=%q, want ok", recorder.Body.String())
    }
}
~~~

The app listens on port 8080 and exposes `/healthz` for testing over HTTP from the host. It handles SIGTERM/SIGINT for graceful shutdown; this matters when deploying and replacing containers. Since the example neither reads nor writes files at runtime, it suits running under an unprivileged UID with a minimal filesystem.

### 2.2. Dockerfile with build, test, certs, and runtime

~~~dockerfile
# syntax=docker/dockerfile:1

# Stage 1: contains compiler and source.
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY main.go main_test.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server .

# Stage 2: testing. Runtime depends on this stage so tests run.
FROM build AS test
RUN --mount=type=cache,target=/root/.cache/go-build \
    go test ./...

# Stage 3: source of CA certificates for runtime.
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

# Stage 4: final image without a shell or package manager.
FROM scratch AS runtime
COPY --from=test /out/server /server
COPY --from=certs /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

**Following the data flow:**

1. `build` contains the Go compiler, source, and test files; `CGO_ENABLED=0` tells Go to build a binary without cgo dependencies in this example. `-trimpath` and `-ldflags="-s -w"` strip certain metadata/symbols unneeded at runtime, trading off debug info.
2. `test` starts from `build` and runs `go test ./...`. Because runtime runs `COPY --from=test`, the test stage is a **dependency of the runtime output**, forcing BuildKit to finish tests before creating the final image.
3. `certs` installs `ca-certificates` to obtain the trust file for outbound TLS connections. Runtime copies only the CA bundle file, **not the package manager** or entire Alpine stage.
4. `runtime` starts from `scratch`, holding only the copied binary and CA bundle plus OCI/Docker metadata. It lacks `/bin/sh`, `ls`, `curl`, a package database, or Go source code.
5. `USER 10001:10001` sets an unprivileged user. Since the app listens on port 8080 and does not write files, there is no need to assign ownership of a data directory here.

Note: `scratch` is an **empty base image**, not a full Linux distribution. The kernel remains the host/backend Linux kernel of Docker Engine. The built binary must match the target architecture and not rely on dynamic libraries missing at runtime.

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
coverage
tmp
bin
dist
*.log
~~~

Do not ignore `main_test.go` in this lesson because the `test` stage needs it. In other projects, design ignore rules around sources required by build and test. `.dockerignore` blocks sending unnecessary files in the **build context**, yet does not stop a stage from pulling sensitive data from other sources.

### 2.3. Build, run, and verify

Inside the directory just created:

~~~bash
docker buildx version
docker buildx build --target runtime --progress=plain --load -t multistage-go:1 .
docker image inspect --format '{{.Config.User}}' multistage-go:1
docker image inspect --format '{{.Size}}' multistage-go:1
docker history multistage-go:1
~~~

`--target runtime` specifies the stage to export. `--load` loads the single-platform result into the local Docker image store for `docker run`; under certain drivers/settings, plain `docker build` also loads automatically. `--progress=plain` lets you watch build and test order. If tests fail, building the runtime image must fail.

Run:

~~~bash
docker run -d --name multistage-go -p 127.0.0.1:8088:8080 multistage-go:1
docker ps --filter name=multistage-go
docker logs --tail 30 multistage-go
~~~

Open `http://127.0.0.1:8088/healthz` in a browser on the host or call:

~~~bash
curl http://127.0.0.1:8088/healthz
~~~

Expected output:

~~~text
ok
~~~

Windows PowerShell 5.1 may alias `curl`, so use `curl.exe` if you want standard curl syntax. Host port `8088` listens only on loopback and forwards to container port `8080`.

Stop and inspect logs:

~~~bash
docker stop multistage-go
docker logs --tail 30 multistage-go
docker rm multistage-go
~~~

You should see logs reporting signal reception and HTTP server shutdown. The container stores no persistent data; if an app needs persistent storage, attach appropriate volumes/networking/resources for the target environment.

### 2.4. Why can't you docker exec sh into scratch?

The following command is **expected to fail** while the container is running:

~~~bash
docker exec -it multistage-go sh
~~~

Reason: the `scratch` image has no `sh` executable. This is not a Docker Engine failure. For production troubleshooting, rely on logs, metrics, HTTP health endpoints, `docker inspect` metadata, or organization-approved debug utilities. Do not add a shell and package manager to runtime just for convenience if other observability mechanisms meet requirements.

In this lab, if you want to try `exec`, do so **before** calling `docker stop` and `docker rm`. Once a container stops, `exec` fails because PID 1 is no longer running.

## 3. Alternative: runtime images with a minimal operating system

Not every application can run on `scratch`. Java needs a JVM; Node.js needs the Node runtime; Python needs an interpreter and modules; C/C++ or Go apps using cgo may need libc and shared libraries. In those cases, select a maintained, compatible runtime base instead of forcing `scratch`.

| Application type | Build stage | Typically suitable runtime stage | What to verify |
| --- | --- | --- | --- |
| Pure Go, `CGO_ENABLED=0` | Image with Go toolchain | `scratch` or distroless/static | Architecture, CA certs, timezone, writable paths |
| Go with cgo, C/C++ | Compiler, linker, headers | Base with matching libc and shared libraries | musl/glibc, loader, soname, architecture |
| Java/Kotlin | JDK, Maven/Gradle | JRE or compatible Java runtime image | Java version, trust store, fonts/TZ if used |
| Node.js/TypeScript | Node + dev dependencies + transpiler | Node runtime with production dependencies | Native modules, Node ABI, Alpine musl vs. Debian glibc |
| Python | Python + compiler/wheel build tools | Python runtime + production dependencies | CPython/ABI, platform wheels, system libraries |
| React/Vue static frontend | Node + bundler | Nginx/Caddy/static server | Built assets, route fallback, server config |
| .NET | SDK | ASP.NET runtime or runtime-deps per publish mode | Framework dependencies, globalization, certificates |

Keeping required libraries **does not mean** copying every library from the builder. Identify the artifact's runtime dependencies, pick a compatible runtime base, and test the container with real functionality.

### 3.1. Dynamic linking: file exists yet fails to execute

A confusing error: a binary sits at the exact path inside a scratch image, yet Docker reports something like `no such file or directory` on startup. The cause can be a missing **dynamic loader** or a shared library referenced by the binary, rather than the binary file itself being absent.

For instance, a program compiled against glibc may need the corresponding loader and libraries. Copying only the executable into Alpine/musl or scratch may fail even if the CPU architecture matches.

When verifying:

- Use `file`, `ldd`, or `readelf` in a **build/debug environment with tools**, if supported by the binary type and tools.
- Cross-check libc (glibc/musl), library versions, architecture, and loader path.
- Do not just manually copy a few `*.so` files and consider it complete; check the full closure of runtime dependencies and security patching.
- In the Go example above, `CGO_ENABLED=0` builds a binary needing no libc for the packages used; do not blindly apply this to Go projects depending on cgo.

### 3.2. CA certificates, timezones, and system data

Even a binary with zero shared library dependencies may still need **data**:

| Data | When needed? | Symptom if missing |
| --- | --- | --- |
| CA bundle | Outbound HTTPS/TLS verification | Certificate verification failure |
| Zoneinfo/tzdata | App uses named timezones like `Asia/Ho_Chi_Minh` | Fails to load location/timezone depending on runtime |
| Locale/ICU | Locale-aware sorting/formatting/languages | Wrong formatting or missing globalization data |
| `/etc/passwd`, `/etc/group` | Tool needs username/group lookup | `whoami` or user lookup fails even with valid UID |
| `/tmp` or writable home | Creating temp files, caches, sockets | `Permission denied` or path does not exist |
| Fonts/media libraries | PDF, image, or text processing | Missing fonts, render or library load errors |

Copy only files with proven need; also remember to check licenses, sources, security updates, and distribution policies for runtime data.

For example, Go on `scratch` running `USER 10001:10001` without `/etc/passwd` still works because the kernel operates on numeric UIDs. If code uses `os/user` for name lookups, add proper account entries or use a base that provides them rather than assuming no app needs them.

## 4. Multi-stage for Node.js: separating build and runtime dependencies

Another common case is TypeScript or bundled apps. The build stage needs `devDependencies`, while runtime usually needs only compiled JavaScript and runtime `dependencies`.

Illustrative Dockerfile for **a project with `package.json`, `package-lock.json`, a `build` script, and `dist/` output**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src/ ./src/
COPY tsconfig.json ./
RUN npm run build

FROM node:24-alpine AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

Meaning:

- Stage `build` installs dev dependencies as well so the compiler/transpiler can generate `dist/`.
- Stage `runtime` installs **production dependencies** per the lockfile; it does not copy the builder's `node_modules` containing dev dependencies.
- Only `COPY --from=build /app/dist ./dist` brings the built artifact into the final image.
- `USER node` sets a non-root identity if runtime does not need writes outside permitted paths.
- `RUN --mount=type=cache` is a **builder package download cache**; mount contents are not committed into the image.

This is a **pattern to adapt** per project, not a standalone Dockerfile without source, a `build` script, and real outputs. With native modules, the same Node tag on a different architecture or libc can still fail. If runtime runs non-root and writes inside `/app`, prepare suitable ownership/mounts.

**Do not confuse `devDependencies` with "all packages unneeded at runtime."** A dependency placed in the wrong group can make runtime fail with `Cannot find module`. Test the final image (not just the builder) to verify the real dependency closure.

### 4.1. Why not just RUN rm -rf node_modules and reinstall?

If the builder already wrote the entire dependency set into an image layer, a later `RUN rm -rf node_modules` only **hides** data in the merged filesystem. The old layer can remain and inflate the image size.

With multi-stage builds, the runtime stage starts from a fresh base and copies only needed outputs; build-time dependencies from the builder stage **do not enter the final image's layers**. This is a concrete advantage over installing and deleting inside a single stage across layers.

## 5. Selecting stages with --target for testing and debugging

Docker lets you specify which stage to export:

~~~bash
docker buildx build --target build --load -t multistage-go:builder .
docker buildx build --target test --progress=plain --load -t multistage-go:test .
docker buildx build --target runtime --progress=plain --load -t multistage-go:runtime .
~~~

These commands apply to the Go Dockerfile in section 2 with a builder supporting local image loading. The `builder`/`test` images are for development or CI inspection only, not production deployment. `runtime` is the stage stripped of compiler/source.

You do not need to **push** every stage to a registry. Export builder/test images only for approved purposes, as they may hold source code, internal tools, intermediate artifacts, and build metadata.

### 5.1. Avoid tests outside the dependency graph

Consider this example:

~~~dockerfile
FROM golang:1.24-alpine AS build
# Build binary...

FROM build AS test
# RUN go test ./...

FROM scratch AS runtime
COPY --from=build /out/server /server
~~~

If runtime copies only from `build` and does not reference `test`, BuildKit may **skip executing the test stage** when building target `runtime`. This is not a bug; the build only needs stages the target depends on.

Two ways to keep control:

1. Have the pipeline run `docker buildx build --target test ...` and **only** build/push runtime after tests pass.
2. Make runtime depend on the test stage output (like section 2 using `COPY --from=test`) if you want test checks tied directly inside the Dockerfile.

When CI runs multiple test types (unit, integration, security), it is usually cleaner to separate steps and results instead of cramming every check into one Dockerfile line.

## 6. BuildKit caching and why selective copying is faster

A builder stage has many inputs: the Dockerfile, dependency manifests, source code, build args, and downloaded artifacts. When source code changes, we want to **avoid re-downloading/re-installing every dependency** if the lockfile did not change.

Common pattern:

~~~dockerfile
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/server .
~~~

This pattern is for **projects containing both `go.mod` and `go.sum`**; the small Go lab in section 2 has no `go.sum`, so do not use this snippet verbatim there. The idea is copying manifests first so the dependency download layer can be reused; source changes normally invalidate only subsequent steps.

With BuildKit, cache mounts retain downloaded/compiled data:

~~~dockerfile
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server .
~~~

**Distinction:** BuildKit layer caching can **skip** a valid step; cache mounts ensure that when a step must re-run, tools still leverage cached data. Mount contents do not commit into the final image, while a binary written to `/out/server` outside the mount can be copied via `COPY --from` into runtime.

### 6.1. .dockerignore and selective COPY

`COPY . .` from the build context can accidentally pull `node_modules`, logs, test fixtures, coverage, stale `dist`, or sensitive files into the builder. Even when the final image does not copy the whole builder, sending unneeded files into the context increases build time and risk.

Combine these practices:

- `.dockerignore` to exclude files not permitted in the context.
- Selective `COPY` so a stage receives only the files it needs.
- Selective `COPY --from` so the runtime image receives only runnable artifacts.
- Manage secrets with `RUN --mount=type=secret` or SSH mounts instead of `COPY` and `ARG` holding credentials.
- Pin/test dependencies appropriately, update base images, and verify image digests at release.

## 7. Multi-platform builds and avoiding wrong-architecture binaries

Multi-stage builds do not automatically guarantee binaries target the right CPU architecture. When building for `linux/amd64` and `linux/arm64`, watch the **build stage platform** and cross-compilation flags.

A common Buildx pattern for Go:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

BuildKit supplies built-in platform ARGs in the build context; once `ARG TARGETOS` and `ARG TARGETARCH` are declared inside the stage, shell commands can use them. `FROM --platform=$BUILDPLATFORM` runs the Go toolchain on the builder's native platform, while `GOOS`/`GOARCH` select the binary target. This fits Go apps without cgo; other languages/native libraries may require cross-toolchains or native architecture builds.

With a supporting registry/builder and permissions, you can publish a multi-platform manifest:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 --push -t registry.example.com/team/app:1 .
~~~

This is an **illustrative command**; substitute your repository and credentials and ensure the pipeline follows policy. `--push` sends the result to a registry. `--load` is typically for loading one platform into a local Docker image store; do not assume multi-platform outputs load cleanly into every image store setup.

**Remember:** unit tests executed on the builder's architecture **do not prove** that cross-compiled binaries run on the target architecture. Execute integration/smoke tests on target platforms or controlled emulation/runner environments.

## 8. File permissions, config, and persistent data at runtime

Small images must not trade away safe operations. With `USER 10001:10001`, verify:

1. Binaries and runtime libraries have **read/execute permissions** for that user.
2. Working directories and readable config files have matching permissions.
3. If writable directories exist, create/assign permissions upfront, or mount volumes/binds with appropriate ownership.
4. Logs should prefer STDOUT/STDERR for Docker logging collection; do not bake log directories unnecessarily into images.
5. Port and DNS connectivity match the application; `EXPOSE` only documents ports, while `docker run -p` or Compose `ports` publish host ports.

Example runtime with a temporary writable path:

~~~dockerfile
FROM alpine:3.21 AS runtime
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app
COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
~~~

This is an **alternative pattern** for apps needing a writable directory, not an extra stage appended to the `scratch` Dockerfile above. Choose a runtime base and ownership matching real dependencies. In a `scratch` image, there is no `mkdir` or `chown` available at runtime; writable directories must be prepared properly during build or supplied by mounts with matching numeric permissions.

**Bind mounts/volumes can mask image paths:** `COPY --chown` or `RUN chown` in the runtime stage **does not alter permissions of host mount sources** or pre-populated volumes. If you change an application's UID after deployment, review existing data and plan permission migrations carefully.

## 9. Supply chain security: multi-stage does not erase leak history

Suppose a build stage runs:

~~~dockerfile
# UNSAFE: illustrative only, never use with real secrets.
FROM alpine:3.21 AS build
COPY .env /src/.env
RUN rm /src/.env

FROM alpine:3.21 AS runtime
CMD ["sh"]
~~~

The runtime image does not copy `/src/.env` from the builder. That **does not guarantee** the secret never existed in builder caches, logs, build context, provenance, or an exported builder stage image. If builders are shared or caches exported to a registry, leak exposure must still be assessed.

Combined practices to apply:

- Never put secrets in source/build context; use `.dockerignore` and repository controls.
- Use BuildKit secret mounts or SSH mounts to supply credentials only to the step that needs them.
- Never pass secrets via Dockerfile `ARG`/`ENV` or print them to build logs.
- Never push builder/test stages to public registries if they contain internal sources/artifacts.
- Verify runtime images with scanning, appropriate SBOM/provenance, digest pinning, and registry access controls.
- When credentials accidentally enter distributed layers/caches/artifacts, **revoke/rotate the credentials**, scope the exposure, fix the build source, and ship a clean artifact; deleting a tag or running `docker rmi` does not revoke existing copies.

Multi-stage builds can **reduce the runtime image attack surface** by dropping compilers, toolchains, and unnecessary files. Still, vulnerabilities can reside in the compiled binary, runtime base, copied libraries, or runtime config. A small image is not automatically CVE-free; a shell-less image does not automatically make an app secure.

### 9.1. Do not assume --target test always executes

In section 2, runtime ran `COPY --from=test` to bind tests into the dependency graph. If you remove that dependency, the pipeline must execute tests as a mandatory step and check exit codes before building/pushing the runtime image. A runnable image does not prove all tests ran.

### 9.2. Inspect images with evidence

~~~bash
docker history multistage-go:1
docker image inspect --format '{{.Config.User}}' multistage-go:1
docker image inspect --format '{{.Size}}' multistage-go:1
docker image inspect --format '{{json .Config.Entrypoint}}' multistage-go:1
docker system df
~~~

`docker history` of a runtime image does not list every step of uninherited builder stages. Even so, the runtime image still requires verification of actual files, dependencies, manifests, vulnerabilities, and runtime behavior. Inspecting image metadata also does not prove secrets avoided intermediate caches.

## 10. How to determine the exact files and libraries to copy

To avoid copying too much or omitting needed data, follow a concrete workflow:

~~~mermaid
flowchart TD
    A["Identify how the app starts"] --> B["List binary/interpreter and runtime deps"]
    B --> C["Check dynamic libraries and data files"]
    C --> D["Identify config, CA/TZ, assets, runtime writable paths"]
    D --> E["Design COPY --from and runtime base"]
    E --> F["Build final image and smoke test"]
    F --> G{"Runs on target platform?"}
    G -->|No| H["Read logs and add exact missing dependency"]
    H --> E
    G -->|Yes| I["Scan, measure size, and release by digest"]
~~~

Checklist when reviewing a Dockerfile:

| Question | How to check | Common decision |
| --- | --- | --- |
| Which file is the main runnable artifact? | Check entrypoint, build outputs | Copy exact binary/JAR/dist |
| Does runtime need an interpreter? | Check artifact type | Choose an image with appropriate Node/Python/JRE |
| Does the binary have shared libs? | Inspect linker/runtime dependencies | Add libraries or change runtime base |
| Are there outbound HTTPS calls? | Test real TLS connections | Include appropriate CA bundle |
| Are TZ/locales/fonts needed? | Test features that use them | Add corresponding data without copying the whole OS |
| Must files be written? | Check paths and UID/GID | Supply proper mounts/ownership |
| Was the artifact tested? | CI tests and runtime smoke tests | Block release if tests fail |
| Are extra build/debug files present? | Inspect image/layers, SBOM | Keep out of runtime |
| Are secrets in the image? | Review context, commands, scans | Supply secrets at runtime/build via dedicated mechanisms |

Some seemingly "tiny" file groups are critical: certificate trust stores, `/etc/nsswitch.conf` in certain runtimes, native library loaders, fonts for PDF rendering, or timezone data. Copying decisions must rest on **tested functionality**, not size alone.

## 11. Common issues when moving to minimal runtime images

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `exec /server: no such file or directory` even though binary exists | Missing dynamic loader/shared library or wrong path/architecture | Check ELF/linking, platform, paths; use compatible runtime base |
| `exec format error` | Binary built for wrong CPU architecture or format | Check `--platform`, GOOS/GOARCH, builder, and image manifest |
| `docker exec -it ... sh` errors | `scratch`/distroless lacks a shell | Use logs, inspect, debug stage/approved tools |
| Outbound HTTPS fails with certificate error | Runtime lacks CA bundle or wrong trust store | Copy/install proper CA certs; test TLS |
| Loading named timezone fails | Missing tzdata/zoneinfo | Add when genuinely used |
| `Permission denied` running or writing files | Owner/mode mismatches UID, missing writable dir, or mount masks image dir | Check UID/GID, `COPY --chown`, mode, and mount source |
| Node runtime reports `Cannot find module` | Missing production dependency or unbuilt artifact | Check `package.json`, lockfile, `dist`, and test final image |
| Native module runs in builder yet fails in runtime | Different libc, ABI, Node version, or architecture | Match platform/runtime base, rebuild native deps |
| `go test` missing when building runtime | Test stage not in dependency graph | Have pipeline run `--target test` or make runtime depend on test |
| `COPY --from=...` path not found | Builder output at another path or misspelled stage | Inspect build stage, `WORKDIR`, artifact path |
| Tiny image starts and exits immediately | Wrong CMD/ENTRYPOINT or PID 1 exits | Check `docker ps -a`, `docker logs`, exit code |
| `docker buildx build` succeeds yet `docker run` misses tag | Image not loaded into local store due to driver/output | Use `--load` for single-platform or `--push` then pull |
| Cache and registry still consume lots of space | Builder cache/intermediate stages have separate lifecycles | Check `docker buildx du`, authorized retention/GC; avoid reckless deletion |
| Secrets stripped from runtime yet suspected leaked | Builder stage/cached artifacts held credentials | Rotate secrets, audit artifacts/cache/logs, and rebuild cleanly |

Useful observation commands:

~~~bash
docker ps -a
docker logs --tail 100 multistage-go
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' multistage-go
docker image inspect --format '{{.Id}} {{.Architecture}} {{.Os}}' multistage-go:1
docker history multistage-go:1
docker buildx ls
~~~

`docker logs`/`docker inspect` work only while the container exists; once removed with `docker rm` or run with `--rm`, old container metadata cannot be read. Retain exited containers when investigating, and clean up only after collecting evidence.

## 12. Exercises and completion criteria

### Exercise A: Go multi-stage running on scratch

1. Create `go.mod`, `main.go`, `main_test.go`, `Dockerfile`, and `.dockerignore` per section 2.
2. Build target `runtime` with `--progress=plain`; confirm stage `test` runs and passes.
3. Use `docker image inspect` to check user, size, and entrypoint of the image.
4. Start the container and query `/healthz` to confirm the artifact works; stop with `docker stop`.
5. Explain why `sh` is absent in the `scratch` image and why the image includes a CA bundle even though the demo app makes no HTTPS calls.

### Exercise B: Test stage and --target

1. Review the Dockerfile's `build → test → runtime` relationships.
2. Build target `test` separately and explain how it differs from target `runtime`.
3. In an experimental copy, have runtime copy the binary directly from `build` and predict whether stage `test` is still guaranteed to run.
4. Propose a CI mechanism ensuring tests pass before pushing a production image, even when the test stage is not a dependency of runtime.

### Exercise C: Designing a runtime image for another stack

Choose one of Node.js, Java, Python, or a static frontend, and identify:

- Tools and files needed only for **build**.
- Artifacts that must be **copied** to runtime.
- Required interpreter/JRE/shared libraries and system data.
- Required UID/GID, volumes, and writable directories.
- How to test the final image to ensure no missing dependencies.

If choosing Node.js, explain why the build stage may require `devDependencies`, while the runtime stage should install/copy only production dependencies and `dist`.

### Exercise D: Security and multi-platform release

1. Explain why multi-stage builds reduce runtime image size yet do not guarantee secrets never passed through builder cache.
2. Distinguish BuildKit cache mounts from `COPY --from`: which data stays in cache, and which becomes the final artifact.
3. Describe how to build Go binaries separately for `linux/amd64` and `linux/arm64`, and why testing on one platform does not verify the other.
4. Propose how to record the tested image digest and reference that exact digest in Docker Compose or a compatible orchestrator deployment.

### Cleaning up the lab environment

Once verified and the test containers are no longer needed:

~~~bash
docker ps -a --filter name=multistage-go
docker image ls multistage-go
~~~

Remove only **lab objects** you are sure are no longer needed; avoid broad prune commands that may affect caches, images, or volumes of other projects. If an image was pushed to a registry, deleting the local copy does not delete the registry copy.

**Completion criteria:** you can distinguish build/test/runtime stages, select exact artifacts and runtime dependencies, use `COPY --from` and `--target`, verify the final image runs as an unprivileged user, diagnose shared library/CA/architecture issues, and understand the security limits of multi-stage builds. This forms the foundation for packaging smaller, testable, reliably operable Docker applications without carrying unnecessary build environments.

### References

- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Dockerfile reference: FROM, COPY --from, USER](https://docs.docker.com/reference/dockerfile/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Build cache optimization](https://docs.docker.com/build/cache/optimize/)
- [Docker: BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
- [Docker: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker: docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [OCI Image Specification](https://github.com/opencontainers/image-spec)
