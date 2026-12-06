# Organizing a tool-equipped development stage and a minimal runtime stage

During application development, developers need SDKs, compilers, test runners, Git, a shell, HTTP inspection tools, and sometimes debuggers. Once an application is compiled and deployed, however, most of these tools **do not belong inside containers serving users**. Putting everything into a single image makes releases larger, complicates component tracking, and ships software that serves no operational purpose.

**Multi-stage builds** allow defining multiple stages within the same Dockerfile: **development** for writing and debugging code, **test** for running checks, **build** for producing artifacts, and **runtime** holding only what the application genuinely requires. The build command picks a target stage (*target*), while the resulting final image does not carry all the tools from other stages.

This lesson belongs to the **Multi-stage builds** chapter of the Docker module, connecting Dockerfiles, BuildKit/Buildx, Docker Compose, resource control, image layers, and supply chain security. The focus is on **organizing stages by responsibility and using the right stage in each environment**, not merely shaving off megabytes.

> **Scope:** This lab uses Linux containers with Docker Engine/Docker Desktop, Go in the development/build stages, and a runtime image based on `scratch`. Tag names and ports are for hands-on practice. Example commands assume the Docker CLI has BuildKit/Buildx; do not run them against a production Docker host.

## 1. Distinguishing development and operational environment needs

An application can require very different components across its lifecycle:

| Component or task | Development | Test/build | Runtime |
| --- | --- | --- | --- |
| Compiler, SDK, code formatters | Needed to edit and test runs | Needed to produce/verify artifacts | Usually unneeded for compiled applications |
| Git, Bash, curl, diagnostic utilities | Helpful for developers | May be needed in pipelines | Usually unneeded |
| Source code, unit tests, test fixtures | Needed | Needed | Keep only files genuinely needed at runtime |
| Development-only dependencies | Yes | Yes if used for build/test | No |
| Binary/build output | May not exist yet | Produced | Usually needed |
| Runtime interpreter / shared libraries | Needed when running directly | May be needed for testing | **Must exist** if the application depends on them |
| CA certificates, assets, and runtime data | Depends on features | Should be verified | **Must exist when needed by the app** |
| Main server and port configuration | Runs in dev mode | Verifies startup | Must run reliably |
| Secret/volume/network access | Mocked environment, dev scope | Minimal CI permissions | Granted per production policy |

To design a Dockerfile, ask two independent questions:

1. **To create and test the artifact, which tools do I need?** That is the scope of development/test/build stages.
2. **To solely run the artifact, which files and libraries does the process need?** That is the scope of the runtime stage.

Carrying the entire filesystem directly from development into runtime usually defeats the primary benefit of multi-stage builds: isolating build tools from the release image.

## 2. Multi-stage organization diagram

A practical layout can split stages as follows:

```mermaid
flowchart TD
    B["base<br/>SDK and working directory"] --> D["development<br/>Git, Bash, curl, code"]
    B --> T["test<br/>source + go test"]
    B --> C["build<br/>source + compiler → /out/server"]
    CERT["certificates<br/>CA bundle"] --> R["runtime<br/>binary + CA + non-root user"]
    C -->|"COPY --from=build /out/server"| R
    D -->|"docker build --target development"| DI["Image for developers"]
    T -->|"docker build --target test"| TI["Verification in CI"]
    R -->|"docker build --target runtime"| RI["Image shipped for deployment"]
```

| Stage | Role | When does it become the final image? |
| --- | --- | --- |
| `base` | Sets up shared tools or environment for downstream stages | When targeting `base`; usually only inherited |
| `development` | Runs the app from source with interactive/debug tools | `--target development` |
| `test` | Runs tests and fails the build if tests fail | `--target test` or when another stage depends on it |
| `build` | Compiles and packages artifacts | `--target build` or referenced by runtime |
| `certificates` | Prepares a supporting file set for runtime | Only when targeted or referenced |
| `runtime` | Runs the app with as few components as possible | Usually the **last stage** and the release image |

**Target selection rule:** For a Dockerfile with multiple `FROM`s, a plain `docker build` builds the **last stage** when `--target` is omitted. Passing `--target development` instructs the build to produce the development stage image without advancing to runtime.

**Important BuildKit note:** BuildKit can **skip stages outside the target's dependency graph**. Thus, placing `test` before `runtime` **does not mean** building runtime executed unit tests. CI must invoke `--target test` separately or wire an explicit dependency constraint.

## 3. Lab: one Dockerfile, two distinct experiences

The following example is self-contained and uses only the Go standard library. The result is an HTTP server with a `/health` endpoint. From the same source we will produce:

- Image `stage-lab:dev` with Go SDK, Bash, Git, and curl, suited to live runs and inspection.
- Image `stage-lab:runtime` containing only the static Go binary and a CA bundle needed if extended for HTTPS connections.
- A `test` target enabling CI to fail if unit tests fail.

### 3.1. Create source code and unit tests

In a **separate lab directory** on a machine with Docker CLI, create these files:

`go.mod`

```go
module example.com/multi-stage-lab

go 1.26
```

`main.go`

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func handler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        fmt.Fprintln(w, "ok")
    })
    return mux
}

func main() {
    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", handler()))
}
```

`main_test.go`

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealth(t *testing.T) {
    request := httptest.NewRequest(http.MethodGet, "/health", nil)
    response := httptest.NewRecorder()
    handler().ServeHTTP(response, request)

    if response.Code != http.StatusOK {
        t.Fatalf("expected 200, got %d", response.Code)
    }
    if response.Body.String() != "ok\n" {
        t.Fatalf("unexpected response %q", response.Body.String())
    }
}
```

Design note: `handler()` separates HTTP router creation from opening the listener, so unit tests do not need to bind a real port. In larger projects, the test stage adds test or integration dependencies as appropriate, yet the **runtime stage never needs to carry `*_test.go` files**.

### 3.2. Dockerfile with development, test, build, and runtime

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: shared base solely for development/test/build.
FROM golang:1.26-alpine AS base
WORKDIR /workspace

# Stage 2: development environment with interactive tools.
FROM base AS development
RUN apk add --no-cache bash curl git
COPY go.mod ./
COPY main.go main_test.go ./
EXPOSE 8080/tcp
CMD ["go", "run", "."]

# Stage 3: CI focuses strictly on testing.
FROM base AS test
COPY go.mod ./
COPY main.go main_test.go ./
RUN go test -v ./...

# Stage 4: produce binary. Artifact lives at /out/server.
FROM base AS build
COPY go.mod ./
COPY main.go ./
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server .

# Auxiliary stage: prepare CA trust store without bringing package manager to runtime.
FROM alpine:3.22 AS certificates
RUN apk add --no-cache ca-certificates

# Final stage: free of Go SDK, Git, Bash, curl, or source code.
FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=certificates \
    /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080/tcp
ENTRYPOINT ["/server"]
```

**Note on versions:** The tags `golang:1.26-alpine` and `alpine:3.22` are examples; in real systems choose actively maintained versions, check architecture support, and consider digest pinning for traceability. Never assume tags stay immutable over time.

Reading the instructions:

- `FROM ... AS name` declares **a named stage**. Use names instead of positional numbers so `COPY --from=...` steps remain readable and do not break when inserting stages.
- `FROM base AS development` inherits the filesystem and config of `base`, then installs developer tools and code. It **does not** alter the `base` stage used by build and test.
- `FROM base AS test` executes `go test` when **target test is built**; this stage puts no toolchain or test data into the final runtime.
- `FROM base AS build` uses the compiler and produces only artifact `/out/server`. `CGO_ENABLED=0` suits pure-Go examples; do not force it if an application requires CGO/native libraries.
- `ARG TARGETOS` and `ARG TARGETARCH` receive BuildKit-provided target platform values for `GOOS`/`GOARCH`. For cross-platform builds, ensure the builder can run build tools on the chosen platform; you may use `--platform=$BUILDPLATFORM` on the compiler stage and cross-compile for the target when appropriate.
- `FROM scratch` starts an empty runtime stage, copying only the Go binary and CA bundle. There is no package manager or shell.
- `USER 65532:65532` uses numeric UID/GID because `scratch` has no user database. The demo binary only listens on port 8080 and logs to stdout, so root privileges are unnecessary.
- `EXPOSE` documents the port; to reach it from the host, publish with `-p` or Compose `ports`.

### 3.3. Add .dockerignore to control the build context

In the same directory, create `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
bin/
coverage/
tmp/
```

This file restricts unrelated data from entering the build context; in this lab, the Dockerfile already uses selective `COPY` instructions so it does not automatically copy every host file. In real projects, **never accidentally exclude files the builder needs**, such as `go.mod`, `go.sum`, or assets.

> **Important point:** `.dockerignore` lowers the risk of accidentally pulling data into the build context, yet it **is not a secrets management mechanism**. For credentials needed during a build, use appropriate BuildKit secret/SSH mounts.

## 4. Running targets and observing differences

### 4.1. Run the development stage

From the directory containing the source and Dockerfile:

```bash
docker build --target development -t stage-lab:dev .

docker run -d --name stage-lab-dev \
  -p 127.0.0.1:18080:8080 \
  stage-lab:dev

docker logs stage-lab-dev
curl --fail http://127.0.0.1:18080/health
```

On the first run, `go run .` compiles the application at container startup, which may take a moment before the HTTP server is ready. If `curl` fails right after `docker run -d`, check `docker logs` and retry **after** the server logs that it is listening; do not immediately assume port mapping is wrong.

The development container includes tools for inspection:

```bash
docker exec stage-lab-dev go version
docker exec stage-lab-dev git --version
docker exec stage-lab-dev bash -lc 'curl -fsS http://127.0.0.1:8080/health'
```

Inside the container, `127.0.0.1:8080` is the **container's** loopback; from the host, hit the published port `127.0.0.1:18080`. Having `go`, `git`, `bash`, and `curl` present is **intentional for the development environment**, not an issue to "optimize away" inside this stage.

### 4.2. Run unit tests separately with --target test

```bash
docker build --target test --progress=plain -t stage-lab:test .
```

In the build logs, check the output of `go test -v ./...` and `TestHealth`. If tests fail, the test stage fails and must not be considered release-ready.

**Do not infer that `docker build --target runtime` ran tests** simply because the Dockerfile places `FROM base AS test` above runtime. In this design, runtime depends on `build` and `certificates`, **not** on `test`. A standard pipeline runs a test target build step before releasing:

```text
Inspect source → build --target test → build --target runtime
→ verify runtime image → push/deploy
```

This forms a **CI/CD verification gate**. If the application has integration or end-to-end tests, those require matching infrastructure conditions and cannot be replaced solely by unit tests.

### 4.3. Build and run the minimal runtime image

```bash
docker build --target runtime -t stage-lab:runtime .

docker run -d --name stage-lab-runtime \
  -p 127.0.0.1:18081:8080 \
  stage-lab:runtime

curl --fail http://127.0.0.1:18081/health
docker logs stage-lab-runtime
```

Expected output for both dev and runtime variants at `/health` is `ok`. The difference lies in **how the images carry tools and artifacts**, not in the application's HTTP contract.

Try launching a shell inside the runtime image:

```bash
docker exec stage-lab-runtime /bin/sh
```

The command above is **expected to fail** because `scratch` has no shell. That does not mean the runtime image is broken; it reflects deliberate minimalism. Rely on logs, metrics, healthchecks, or an authorized separate debug image for runtime diagnostics rather than adding a shell to the production image.

## 5. Verifying the runtime image carries no dev tools

Inspect images and history:

```bash
docker image ls stage-lab
docker image history stage-lab:dev
docker image history stage-lab:runtime
docker image inspect --format '{{.Size}}' stage-lab:dev
docker image inspect --format '{{.Size}}' stage-lab:runtime
docker image inspect --format '{{json .Config.Entrypoint}}' stage-lab:runtime
docker image inspect --format '{{json .Config.User}}' stage-lab:runtime
```

Typically the development image is larger due to the Go SDK and tools, while runtime holds only the binary and certificate bundle. **Do not memorize a fixed MB figure**: sizes vary by base image digest, architecture, compiler, and application. Local unpacked image size also differs from compressed bytes transferred across a registry.

When reading `docker image history`, separate **filesystem layers** from instruction metadata history: `USER`, `CMD`, and `EXPOSE` may not create filesystem layers. Ensuring runtime lacks Git/Bash/curl comes from picking `FROM scratch` and copying artifacts selectively, not merely from the line count in history.

Functional verification is equally essential: the runtime must actually start, have permission to read files, and reach required services. "No shell" or "smaller" **does not by itself prove** security or production readiness.

## 6. Organizing stages for Docker Compose development and production

Docker Compose supports `build.target` to pick a stage in the Dockerfile. Example `compose.yaml` using the **same Dockerfile** for two differently run services:

```yaml
services:
  dev:
    profiles: ["dev"]
    build:
      context: .
      target: development
    volumes:
      - ./:/workspace
      - go-build-cache:/root/.cache/go-build
    ports:
      - "127.0.0.1:18080:8080"

  prod:
    build:
      context: .
      target: runtime
    ports:
      - "127.0.0.1:18081:8080"

volumes:
  go-build-cache:
```

Launch each environment:

```bash
# Run the development service separately when needed
docker compose --profile dev up -d --build dev
docker compose --profile dev logs -f dev

# Run the service using the runtime image (still a local simulation)
docker compose up -d --build prod

# Clean up the lab project services
docker compose --profile dev down
```

**Points to understand:**

- `build.target: development` picks the development stage containing tools such as Git, Bash, and curl.
- `build.target: runtime` builds the image from the minimal final stage without the toolchain.
- Bind-mounting `./:/workspace` into `dev` exposes host source inside the container, allowing code edits without rebuilding the image for minor source tweaks.
- **Bind mounts do not automatically enable hot reload.** In this example, `go run .` starts once at launch; editing source requires restarting the service or adding a controlled file watcher as an extra dev tool.
- The named volume `go-build-cache` persists the Go compilation cache in dev to avoid recompiling everything from scratch; this is a **dev service runtime volume**, distinct from BuildKit build cache.
- Never include source code bind mounts, build caches, or dev tools in the `prod` service. `profiles` only toggles services in Compose operations—it **is not access control** for the Docker host.
- In real deployments, Compose can reference images already built and pushed by CI rather than rebuilding on production hosts; runtime environment config, volumes, networks, resource limits, and secrets must be managed separately.

In Compose, the service name `prod` is only an example label—it **does not make it production-grade**. Production quality also requires TLS, secrets, logging, rollback, healthchecks, network policies, and host security.

## 7. Organizing stages to reduce duplication without pulling wrong dependencies

### 7.1. Intentional inheritance

A common layout uses a `base` stage holding the SDK and working directory, then branches out:

```dockerfile
FROM golang:1.26-alpine AS base
WORKDIR /workspace

FROM base AS development
RUN apk add --no-cache bash git curl

FROM base AS build
# Keep only the baseline tools required to compile.

FROM scratch AS runtime
# COPY only artifacts genuinely needed from the build stage.
```

**Do not put Git/debug toolchains into `base` if only development needs them.** While doing so would not inflate the final `scratch` image directly, it forces build/test stages to inherit unneeded tools, increasing build time and the build environment's attack surface.

When multiple stages share the same dependencies, you can add a dedicated `deps` stage for controlled dependency installation. Exact choices per project depend on the language and build system; avoid a single "everything included" stage just to type fewer Dockerfile lines.

### 7.2. COPY ordering and cache efficiency

For Go projects using external modules, separate dependency downloads from source changes:

```dockerfile
# Illustrative sample; requires go.mod and go.sum to actually exist.
FROM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

When code changes while `go.mod`/`go.sum` remain unchanged, the module download step can hit cache. Cache mounts are managed by BuildKit and **are not automatically copied into the runtime image**. The lab in section 3 uses only the standard library so it has no `go.sum`; do not paste this snippet verbatim into the lab when that file does not exist.

When handling secrets during a build, never pass keys/tokens via `ARG` or `ENV`. Use `RUN --mount=type=secret` or `RUN --mount=type=ssh` per protocol, scoping them strictly to the step that needs them.

### 7.3. Building the right targets in CI/CD

A minimal pipeline might look like:

```bash
docker buildx build --target test --progress=plain .
docker buildx build --target runtime --load -t stage-lab:ci .

# Smoke test of the final image before deciding to publish/deploy:
docker run --rm -d --name stage-lab-ci \
  -p 127.0.0.1:18082:8080 \
  stage-lab:ci
curl --fail http://127.0.0.1:18082/health
docker rm -f stage-lab-ci
```

Real CI should wait for health/readiness and clean up containers even on test failure, rather than calling `curl` immediately after `docker run -d`. With a `docker-container` builder, `--load` is typically required to pull a single-platform image into the local store; when releasing via a registry, use `--push` along with proper signing/verification steps.

**Note:** Do not treat a cached build success as proof that tests re-executed on this run. When you need to re-verify tests against current dependency state, read stage logs and consider controlled cache invalidation.

## 8. Dependencies to retain in the runtime stage

The rule "copy only the binary" holds only for qualifying apps. The Go example here uses `CGO_ENABLED=0`, only the standard library, and copies a CA bundle, fitting `scratch`; other projects require more.

| Application type | Builder/development needs | What runtime may genuinely require |
| --- | --- | --- |
| Pure Go, static binary | Go SDK, Git, debugger | Binary, CAs, timezone data if using timezone features |
| Go with CGO/native C | C compiler, headers, linker | Dynamic loader, `libc`, and matching shared libraries |
| Node.js/TypeScript | Node SDK, TypeScript compiler, test/dev dependencies | Node runtime, JS output, production packages, and native addons |
| Python | Pip, wheel compiler, build tools, test deps | Python interpreter, runtime wheels/packages, shared libraries, templates |
| Java | JDK, Maven/Gradle, test tools | Suitable JVM/JRE or jlink runtime, JAR, CAs, and runtime data |
| Apps rendering PDFs/images | Font/build tools, renderers | Fonts, fontconfig, native rendering libraries as needed |

Common failures in minimal runtimes include:

- **Missing CA certificates:** outbound HTTPS fails certificate validation while local HTTP endpoints still respond.
- **Missing timezone/locale:** app starts yet computes schedules or formats dates incorrectly in certain timezones.
- **Missing native loader or libraries:** binary exists yet `exec` fails with "no such file or directory", "error loading shared libraries", or architecture mismatch.
- **Missing assets/templates:** main routes work while report generation, emails, or HTML rendering fail.
- **Wrong UID/GID:** non-root runtime cannot read copied files or lacks write permissions to data directories.
- **No shell:** debugging via `docker exec -it CONTAINER sh` fails; rely on proper observability instead of modifying the image for convenience.

The runtime dependency set must be **measured and tested on the final image**, never guessed purely from the framework name.

## 9. Comparison with organizing Node.js/TypeScript

For a Node.js project with `package-lock.json`, a `build` script, and entrypoint `dist/server.js`, stages can be structured as:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS base
WORKDIR /app
COPY package.json package-lock.json ./

FROM base AS development
RUN npm ci
COPY . .
CMD ["npm", "run", "dev"]

FROM development AS build
RUN npm run build

FROM base AS production-deps
RUN npm ci --omit=dev

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=production-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
CMD ["node", "dist/server.js"]
```

This is an **illustrative pattern** for projects with matching package scripts, not runnable standalone without source/lockfile. Note:

1. Development needs full `npm ci` to run bundlers, test runners, and tooling.
2. The build stage uses the devDependencies-equipped environment to run `npm run build`.
3. The production-dependency stage runs only `npm ci --omit=dev`, separating runtime packages from build tools.
4. Runtime still retains the **Node interpreter** and runtime packages; it cannot move to `scratch` merely because TypeScript compiled to JavaScript.
5. If runtime reads templates, static assets, or migrations, copy those exact folders. With native addons, ensure matching architecture/ABI and system shared libraries in the production stage.
6. Use `.dockerignore` to prevent host `node_modules` from overwriting dependencies installed inside the container.

Here is the core point: **the development stage can hold many tools; the runtime stage needs not just fewer files, but the exact right files**. Blindly shrinking size by dropping packages can yield a broken image.

## 10. Stage security and operations

### 10.1. Why not use the development image in production?

Development images typically contain shells, Git, SDKs, debuggers, source code, and sometimes test fixtures. Useful for coding, yet in production they:

- Expand the surface requiring vulnerability tracking and patching.
- Risk exposing source code or config that does not belong in release artifacts.
- Enlarge images, slowing pulls and raising storage/transfer costs.
- Encourage live-patching running containers instead of rebuilding cleanly from source.

A minimal runtime image does not guarantee complete security; you must still update bases, scan dependencies, manage secrets, and enforce network, runtime user, and resource limit controls.

### 10.2. Build caches and intermediate stages are also assets to protect

Not copying the toolchain into runtime does not mean build files **vanished from the builder**. BuildKit may retain caches, intermediate snapshots, and metadata on the build host or external caches. When working with private sources, build secrets, or proprietary dependencies:

- Never copy secrets into image layers even in the builder stage.
- Use BuildKit secret/SSH mounts properly, restricting permissions and lifetime.
- Never push caches holding internal data to public registries.
- Restrict access to CI runners, Docker sockets/Engines, and registries; manage cache retention.
- For production images, copy only required artifacts and inspect images/layers before releasing.

### 10.3. Avoid "debugging by modifying the runtime image"

When the runtime stage lacks a shell or curl, better investigation methods include:

- `docker logs`, `docker inspect`, metrics, and health endpoints.
- A standalone `debug` target sharing the same source/artifact yet equipped with diagnostic tools, never published as the primary release.
- An ephemeral debug container attached to the same network when authorized, rather than baking SDKs into runtime.
- For missing dependency bugs, add the exact missing component to the runtime stage, rebuild, and test—never patch a container filesystem and `docker commit` it as a release strategy.

## 11. Troubleshooting table

| Symptom | Possible cause | How to check and fix |
| --- | --- | --- |
| Default `docker build` outputs runtime image when learner wants Bash | Docker builds the last stage; runtime has no Bash | Build `--target development` and run the dev image |
| `docker run stage-lab:dev` starts slowly at first | `go run .` compiles at container startup | Check logs, wait for ready; production uses prebuilt binary |
| Runtime build succeeds while code has failing unit tests | Test stage is not in runtime's dependency graph | Have CI build `--target test` separately and check exit code |
| `COPY --from=build` reports file not found | Artifact not built or output path mismatch | Verify `go build -o /out/server` path and `COPY` |
| Dev runs fine yet runtime reports missing library | Final stage lacks all runtime deps | Check dynamic loader, shared libs, CAs, assets; choose suitable base |
| Runtime has server file yet fails to execute | Wrong CPU/OS arch, file permissions, or missing ELF loader | Check platform, `CGO_ENABLED`, permissions, and ABI |
| `docker exec ... sh` fails on runtime | `scratch` image has no shell | Use logs, debug stage, or separate tools |
| Edited dev source yet HTTP output stays stale | Bind mount does not auto-restart `go run .` | Restart dev process or add a file watcher |
| `go.mod` missing during COPY | Wrong context or `.dockerignore` filtered it out | Check `docker build ... .`, files, and ignore rules |
| `npm ci --omit=dev` leaves Node runtime missing a module | Runtime package mistakenly listed in `devDependencies` | Fix package manifest and test the final image |
| Dev and runtime images confused during deployment | Same tag, unclear target/build config | Use distinct tags, manage `build.target`, verify digests/artifacts |
| CI builds are slow or continually miss cache | `COPY` source before dependency manifests; unstable cache | Separate dependency install from source, use appropriate cache mounts |

## 12. Checklist for choosing purpose-fit stages

Before shipping an image to environments serving real users, the team should confirm:

1. The Dockerfile has **clearly named stages**; the development stage holds needed tools, while the runtime stage holds only verified dependencies.
2. CI runs `--target test` and checks results rather than relying on `FROM` order.
3. Runtime builds use explicit `--target runtime` or reliably verify runtime is the final stage.
4. `COPY --from` instructions transfer only **intended artifacts** into the final image; never wholesale source, dependency caches, or secret files.
5. Runtime meets startup, API, TLS, timezone, asset, permission, health, and shutdown requirements.
6. Release images exclude compilers, Git, test tools, or shells unless genuinely needed.
7. Build caches, private dependencies, CI credentials, registries, and Docker sockets have proper access controls.
8. Compose/manifests specify exact images, targets, ports, volumes, environments, and resource limits; dev bind mounts stay out of production configs.
9. You have measured comparisons of image size, build duration, and pull time when changing the Dockerfile; never claim optimization by guesswork.
10. Rollback plans and reproducibility from managed source and dependency versions exist.

## 13. Hands-on exercises and review questions

### 13.1. Practice

1. Create `go.mod`, `main.go`, `main_test.go`, and `Dockerfile` per section 3.
2. Build `--target development`, start the container, and verify `go version`, `git --version`, Bash, and curl are available.
3. Build `--target test`, note `TestHealth` output. Try changing the test expectation to observe the test stage fail, then revert.
4. Build `--target runtime`, run the HTTP server on host port `18081`, and confirm `/health` responds.
5. Run `docker exec stage-lab-runtime /bin/sh` and explain why failing is expected behavior.
6. Use `docker image inspect` and `docker image history` to compare both images; record measured sizes rather than assumed numbers.
7. Start Compose service `dev` with the bind mount; edit a log or response string in `main.go` and explain why bind mounts require a restart or file watcher.
8. Propose how to add a template file or CA trust store to runtime, and test the feature relying on that file.

### 13.2. Conceptual questions

1. Why may a **development stage** include Git, a shell, and a compiler, while the **runtime stage** usually does not need them?
2. How do `--target development` and `--target runtime` differ in resulting image and intended use?
3. Why does declaring `FROM base AS test` before `FROM scratch AS runtime` not guarantee unit tests run during a runtime build?
4. Why can `scratch` run a static Go binary yet fail to run a Node.js application or a Go binary using CGO?
5. When `COPY --from=build /out/server /server` fails, which step should you inspect first?
6. Why does `go run .` fit dev while a precompiled binary fits runtime better?
7. Are Compose `build.target` and Docker CLI `--target` equivalent in purpose? What determines which stage goes into the image?
8. In a project with private modules, why must builder caches still be protected even when the final runtime image contains no Git or SSH agent?
9. Is picking a shell-equipped runtime for easier debugging vs. scratch/distroless for minimalism purely a size trade-off? What factors must be evaluated?
10. If the development image runs fine yet the runtime image fails HTTPS calls, what might runtime be missing and where should you test?

### 13.3. Cleaning up the lab environment

Once finished and certain you are targeting only lab resources:

```bash
docker rm -f stage-lab-dev stage-lab-runtime
docker image rm stage-lab:dev stage-lab:test stage-lab:runtime stage-lab:ci
```

If some variants were never run, Docker may report missing containers/images; delete only **objects actually created**. For Compose, clean up with `docker compose --profile dev down` inside the lab directory. Never run `docker system prune` or remove another project's volumes just to clean up a lab.

## References

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): stage naming, `COPY --from`, `--target`, and stage dependency relationships.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `ARG`, `RUN`, `USER`, and `ENTRYPOINT`.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): Dockerfile structure, base image selection, and maintainable image principles.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): ordering dependency layers, `.dockerignore`, and BuildKit cache mounts.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): supplying secret data during build steps.
- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build.target` for stage selection.
- [Docker Compose Profiles](https://docs.docker.com/compose/how-tos/profiles/): toggling development services with profiles.
- [Docker Docs — Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/): layers, image sizes, and differences between build and runtime data.
