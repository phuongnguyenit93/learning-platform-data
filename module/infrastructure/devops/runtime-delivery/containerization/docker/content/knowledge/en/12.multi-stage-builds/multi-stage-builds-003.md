# Separating dependency, compile, test, and packaging stages

## 1. Context and objectives

A Dockerfile can start directly from an image containing a compiler, download all dependencies, copy source code, run tests, and start the application. This approach is convenient early on but commonly leads to three issues: **the release image retains unnecessary build tools**, **source code edits trigger re-installing dependencies**, and **it is difficult to verify whether the release actually passed tests**.

**Multi-stage builds** allow placing multiple `FROM` instructions in a single Dockerfile. Each `FROM` creates a *stage* with its own filesystem and sequence of build steps. Stages can reference one another by name, share artifacts selectively, and ultimately output only the image belonging to the target stage. This is an essential tool for BuildKit, Dockerfiles, and image release workflows via Docker Engine/registries.

This lesson belongs to the **Multi-stage builds** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, supporting application packaging with Dockerfile/BuildKit/Compose, build optimization, supply chain protection, and troubleshooting during deployment and operations.

After studying this lesson, you can:

- Separate four responsibilities: **dependency**, **compile/build**, **test**, and **package/runtime**.
- Design a stage graph with explicit dependency order instead of merely stacking multiple `FROM` blocks sequentially.
- Use `FROM ... AS`, `COPY --from=...`, and `docker buildx build --target` to retrieve artifacts from the right stage.
- Distinguish tests run in a pipeline from tests **forced to lie on the path that produces the release image**.
- Use BuildKit caching, `.dockerignore`, and lockfiles so source changes do not invalidate too much cache.
- Build Node.js and Go examples, including running unit tests, producing binaries, and packaging non-root runtimes.
- Verify the final image for dependencies, size, CPU platform, security, and startup behavior.

## 2. One Dockerfile, multiple stages: core mechanism

### 2.1 How does a stage differ from a layer?

A **stage** is opened by `FROM`, using a base image or a named stage as its starting point. Inside a stage, instructions such as `COPY` and `RUN` produce new build states. A **layer** is a unit of content/filesystem built and shared in images/caches; you should not treat each stage as exactly one layer.

Example:

```dockerfile
FROM alpine:3.21 AS prepare
RUN mkdir -p /work
RUN printf 'hello\n' > /work/message.txt

FROM alpine:3.21 AS runtime
COPY --from=prepare /work/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

Stage `prepare` creates `/work/message.txt`. Stage `runtime` **does not inherit the entire filesystem** of `prepare`: it starts from `alpine:3.21` and copies only the requested file. Without `COPY --from` or `FROM prepare`, files created in an earlier stage do not automatically appear in a later stage.

The `COPY --from=prepare` instruction transfers **file contents**, and does not re-run commands from the prior stage when a container starts. Once the build finishes, Docker Engine starts containers from the **output image**, rather than executing each stage at runtime.

### 2.2 Naming stages keeps Dockerfiles resilient

Stages are indexed starting from 0, but meaningful names should be used:

```dockerfile
FROM alpine:3.21 AS dependencies
# ...

FROM dependencies AS compile
# ...

FROM compile AS tests
# ...

FROM alpine:3.21 AS runtime
COPY --from=tests /out/app /app
```

Prefer `AS dependencies`, `AS compile`, `AS tests`, `AS runtime` over `COPY --from=2`: when adding or reordering stages, names continue to express intent and reduce accidental mis-copies.

Having multiple stages in a Dockerfile **does not mean every stage runs on every build**. BuildKit can skip stages not needed to produce the selected target. Only when the `runtime` stage genuinely needs an artifact from `tests` must the builder resolve that dependency path.

### 2.3 Building the final stage vs. building a specific target

Normally, when no target is specified, the builder produces output from the **last stage**:

```bash
docker buildx build --progress=plain -t example-app:runtime .
```

Select a stage to stop the build at that point:

```bash
docker buildx build --progress=plain --target tests .
docker buildx build --progress=plain --target compile .
```

`--target tests` is useful when CI only needs to run the test step. However, **building target `runtime` does not automatically run any stage named `tests`** unless that stage lies in `runtime`'s dependency graph. This is a critical boundary when building quality pipelines.

## 3. Four stages with distinct responsibilities

| Stage | Inputs | Work to perform | Outputs | Should not carry into runtime |
| --- | --- | --- | --- | --- |
| **Dependency** | Manifest/lockfile, trusted package sources | Download/install packages and prepare module cache | Dependency tree or reusable install environment | Credentials, download cache, unnecessary build-management packages |
| **Compile / build** | Dependencies and source code | Compile, bundle, generate assets, check syntax | Binary, `dist/`, JAR, or equivalent artifact | Compiler, source tree, debug tools if unneeded |
| **Test** | Artifact, test code, test data | Run unit/integration tests suitable for build scope | Pass/fail status, test results for CI | Test fixtures/credentials, test framework, test reports unneeded at runtime |
| **Package / runtime** | Selected artifacts and runtime dependencies | Create minimal image, user, entrypoint, metadata | Deployable image | Unnecessary source and build-time dependencies |

Separation is not a rigid rule that "each stage may only contain one command." For example, `npm ci` in the dependency stage may resolve the package tree; compile may include transpiling and bundling; test may split into unit tests and binary checks. The main goal is **a clear path from trusted inputs to deployable artifacts**.

### 3.1 Two easily confused paths in the graph

```mermaid
flowchart LR
    SRC["Source + manifest + lockfile"] --> DEPS["dependencies"]
    DEPS --> BUILD["compile"]
    BUILD --> TESTS["tests"]
    TESTS --> RUNTIME["runtime: take artifact from tests"]
    RUNTIME --> IMAGE["Release image"]
    DEP2["prod-dependencies (if needed)"] --> RUNTIME
    SRC --> DEP2
```

In the diagram, the `runtime` stage **depends directly or indirectly** on the `tests` stage, so when building runtime, this path must execute or be reused from valid cache. Independent stages can run in parallel or be skipped by the builder.

If you replace `tests → runtime` with `compile → runtime`, the runtime build can complete **without running tests**, even though the Dockerfile contains a `tests` stage. That is not necessarily wrong if CI already enforces an independent quality gate, but it must be a **deliberate, controlled** decision.

### 3.2 Reliability does not come from stage names alone

The name `tests` does not prove meaningful checks actually occurred. A stage might just run `echo ok`, swallow errors with `|| true`, or run a command that fails to cover the application. Quality gates require:

- The test step actually runs against the defined test suite.
- Failures cause the build to return a non-zero exit code without being swallowed.
- Test data and dependency versions are controlled.
- The pipeline halts release if mandatory tests fail.
- Build results/metadata can be traced back to the commit and released artifact.

## 4. Node.js example: separating dependencies, build, test, and runtime

Suppose a Node.js project using TypeScript or a bundler has the following structure:

```text
project/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── tsconfig.json
├── src/
│   └── server.ts
└── test/
    └── ...
```

Assume `package.json` defines `npm run build` to create `dist/server.js` and `npm test` to run unit tests. A `package-lock.json` matching the manifest is required because `npm ci` requires a valid lockfile.

### 4.1 Complete Dockerfile across the four responsibilities

```dockerfile
# syntax=docker/dockerfile:1

# Shared stage: same distro family and Node major version for build and runtime.
FROM node:22-bookworm-slim AS base
WORKDIR /app

# 1) Dependencies for build/test, including devDependencies.
FROM base AS dependencies
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# 2) Compile/bundle; source edits avoid re-running npm ci if lockfile is unchanged.
FROM dependencies AS compile
COPY . .
RUN npm run build

# 3) Testing based on the dependency tree and built code/artifacts.
FROM compile AS tests
RUN npm test

# Production dependencies: installed separately to keep devDependencies out of runtime.
FROM base AS production-dependencies
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

# 4) Packaging: receives only outputs that passed tests and production dependencies.
FROM base AS runtime
ENV NODE_ENV=production
COPY --from=production-dependencies --chown=node:node /app/node_modules ./node_modules
COPY --from=tests --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json package-lock.json ./
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Meaning:

1. `base` defines the shared Node and distro environment. Choose the base according to ABI/native dependencies, support status, security policy, and deployment platform.
2. `dependencies` copies **manifest/lockfile first** and runs `npm ci` once to prepare all build/test tooling.
3. `compile` copies source after dependency installation and produces `dist/`. Editing a TypeScript file typically invalidates only `COPY . .` and downstream dependent steps.
4. `tests` inherits `compile` and must pass `npm test`.
5. `production-dependencies` reinstalls only runtime dependencies per the lockfile using `--omit=dev`, rather than copying the entire `node_modules` from the build stage.
6. `runtime` receives `/app/dist` **from the `tests` stage**, placing the test step on the release artifact's dependency path. The final image does not need to copy source code, `tsconfig.json`, test code, or the compiler if they are not required at runtime.
7. `USER node` lowers runtime process privileges compared to root. The two `COPY --chown` lines ensure artifacts belong to the right user; temporary writable directories may still need to be prepared per real requirements.

**Applicability condition:** this is a template for a project that actually has `npm run build`, `npm test`, and outputs `dist/server.js`. Next.js, NestJS, Vite, or other frameworks have different artifact and runtime structures; paths, commands, dependency installation, and output policies must be adjusted accordingly.

### 4.2 Why a separate production-dependencies stage?

`npm ci` in `dependencies` installs `devDependencies` as well so build/test tools are available. Carrying that stage's entire `node_modules` over to runtime would ship test runners, compilers, build plugins, and packages unnecessary for the final product.

`npm ci --omit=dev` attempts to install only production-required dependencies per the lockfile. Benefits:

- Reduces unnecessary packages in the runtime.
- Shrinks content pushed to registries/deployment hosts.
- Separates development dependencies from those truly executed.
- Provides an accurate basis for scanning the runtime image matching released components.

**Warning:** some packages contain native addons or lifecycle scripts requiring build toolchains during installation. If `production-dependencies` fails or builds binaries with a different ABI, fix the native module build strategy rather than ignoring errors. Build and runtime images should share a compatible distro base; never arbitrarily copy `node_modules` installed on Alpine/musl onto Debian/glibc.

### 4.3 Is the test gate in this Dockerfile guaranteed?

Because `runtime` uses:

```dockerfile
COPY --from=tests --chown=node:node /app/dist ./dist
```

BuildKit must obtain a result from stage `tests` to copy `dist`. If `npm test` fails, the runtime build cannot complete normally. When the test step reports `CACHED`, it means the builder reused a matching result by cache key—not that the test suite re-executed on every build.

Consider an alternative case:

```dockerfile
FROM compile AS tests
RUN npm test

FROM base AS runtime
COPY --from=compile /app/dist ./dist
```

In this second version, the `runtime` target does not depend on `tests`. BuildKit can **skip `tests`**, so a Dockerfile containing `RUN npm test` still **does not prove the release pipeline ran tests**.

### 4.4 `.dockerignore` configuration for the Node example

```dockerignore
.git
node_modules/
dist/
coverage/
.npm/
*.log
.env
.env.*
```

Do not send `node_modules` from a developer machine into the build context; that tree may hold incompatible native modules and bloat the context. Do not copy stale `dist/` folders from the host if you want to ensure artifacts are built cleanly in `compile`.

If the application needs specific config files at runtime, explicitly copy those **non-sensitive** files or supply them via runtime config/secrets. Do not treat `.dockerignore` as the sole protection for secrets: secrets should never sit in the build context in the first place.

## 5. Go example: dependencies → compile → test → minimal runtime image

Go clearly demonstrates compiling into a binary separated from the toolchain. The following pattern works for a project with:

- Valid `go.mod` and `go.sum`.
- A `main` package at `./cmd/service`.
- Unit tests runnable via `go test ./...` without needing external databases or services.
- Dependencies supporting `CGO_ENABLED=0` builds.

### 5.1 Multi-stage Dockerfile for Go

```dockerfile
# syntax=docker/dockerfile:1

# 1) Dependency: toolchain runs on the builder's architecture.
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS dependencies
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# 2) Compile: copy source after downloading modules.
FROM dependencies AS compile
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/service ./cmd/service

# 3) Test: run native unit tests on the build platform.
FROM compile AS tests
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go test ./...

# 4) Runtime: without carrying the Go compiler and source tree.
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/service"]
```

Why choose this structure?

- `FROM --platform=$BUILDPLATFORM` selects the toolchain for the build host. `ARG TARGETOS` and `ARG TARGETARCH` direct compilation to produce a binary for the target platform requested in BuildKit.
- `dependencies` copies only `go.mod` and `go.sum`; source edits normally do not invalidate `go mod download`.
- `compile` produces a binary with `CGO_ENABLED=0`, reducing C runtime dependencies when supported by the code and libraries.
- `tests` inherits the build stage so it has source code and the compiler to run `go test ./...`.
- `runtime` copies the binary from `tests`, placing the test stage in the dependency graph.
- The distroless static base carries no Go compiler, shell, or package manager, suiting a properly prepared binary. Runs under a non-root UID/GID.

For Go projects **without a `go.sum` file**, `COPY go.mod go.sum ./` will fail. Adjust the dependency stage to match the project structure or generate a valid `go.sum` using `go mod tidy` if external modules are genuinely used; never fabricate checksums.

### 5.2 Testing on the build platform does not mean testing every target

When building `linux/arm64` on an AMD64 machine, `go build` with `TARGETARCH=arm64` produces an ARM64 binary. However, `go test ./...` in stage `tests` usually runs on the **build platform** because the Go toolchain stage is pinned to `BUILDPLATFORM` and the test command does not change `GOARCH`.

This helps avoid running unit tests under unnecessary CPU emulation, yet it **does not prove the ARM64 binary executes and passes tests on ARM64**. If you need exact target verification:

- Run smoke/integration tests inside a container/runtime on a native ARM64 runner.
- Or use an organization-approved emulation/testing environment and verify compatibility.
- Inspect the multi-platform manifest and native dependencies.
- Record build-success evidence and target-architecture execution evidence separately.

### 5.3 Considerations for the runtime image

Not every Go application fits `distroless/static`:

- Projects using CGO/native libraries may require glibc, musl, or appropriate shared libraries.
- TLS may need CA certificates; timezones, fonts, or static data must be provided if used by the app.
- The image lacks `/bin/sh`, so `docker exec ... sh` is not the default debugging method.
- Observability must rely on stdout/stderr, metrics, healthchecks, or approved external diagnostic tools.

Select the runtime base from real dependencies, not just small size. Also check that the base tag/digest remains maintained and satisfies image provenance policies.

## 6. Reproducible hands-on lab: four-stage Go service

The goal is to create a tiny HTTP service using an external dependency so the `dependencies` stage does real work, runs unit tests in `tests`, and places only the binary into the runtime image.

**Prerequisites:** A test Docker Engine/Buildx setup, registry connectivity to pull images and download Go modules, and permission to create a separate lab directory. **Do not run this inside the assigned courseware repository**; these are instructions for learners to practice in their own directory.

### Step 1 — Prepare the layout

```text
multistage-lab/
├── Dockerfile
├── .dockerignore
├── go.mod
├── go.sum            # generated by go mod tidy
└── cmd/
    └── service/
        ├── main.go
        └── main_test.go
```

`go.mod`:

```go
module example.com/multistage-lab

go 1.25.0

require github.com/google/uuid v1.6.0
```

After creating the source files in the next steps, run `go mod tidy` with a compatible Go toolchain to generate `go.sum` containing module checksums. Then the Dockerfile's `COPY go.mod go.sum ./` has all required inputs.

### Step 2 — Write the HTTP application

`cmd/service/main.go`:

```go
package main

import (
    "encoding/json"
    "log"
    "net/http"

    "github.com/google/uuid"
)

func handler(w http.ResponseWriter, r *http.Request) {
    switch r.URL.Path {
    case "/health":
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok"))
    case "/id":
        w.Header().Set("Content-Type", "application/json")
        _ = json.NewEncoder(w).Encode(map[string]string{"id": uuid.NewString()})
    default:
        http.NotFound(w, r)
    }
}

func main() {
    log.Fatal(http.ListenAndServe(":8080", http.HandlerFunc(handler)))
}
```

This is a lab application, not a complete production server: it lacks graceful shutdown, request limits, observability, security policies, and environment-specific resource management.

### Step 3 — Add unit tests

`cmd/service/main_test.go`:

```go
package main

import (
    "encoding/json"
    "net/http"
    "net/http/httptest"
    "testing"

    "github.com/google/uuid"
)

func TestHealth(t *testing.T) {
    rec := httptest.NewRecorder()
    handler(rec, httptest.NewRequest(http.MethodGet, "/health", nil))
    if rec.Code != http.StatusOK {
        t.Fatalf("expected HTTP 200, got %d", rec.Code)
    }
}

func TestID(t *testing.T) {
    rec := httptest.NewRecorder()
    handler(rec, httptest.NewRequest(http.MethodGet, "/id", nil))

    if rec.Code != http.StatusOK {
        t.Fatalf("expected HTTP 200, got %d", rec.Code)
    }

    var body struct {
        ID string `json:"id"`
    }
    if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
        t.Fatal(err)
    }
    if _, err := uuid.Parse(body.ID); err != nil {
        t.Fatalf("invalid UUID: %v", err)
    }
}
```

The unit tests verify endpoint responses and valid UUID output; they **do not** test real network behavior between containers and the Docker bridge. That belongs to runtime smoke/integration tests.

Generate checksums:

```bash
go mod tidy
go test ./...
```

If the learner's machine lacks a Go toolchain, an authorized development environment/builder container can be used to run `go mod tidy`, then bring `go.mod`/`go.sum` into the build context. Do not manually write checksums.

### Step 4 — Use the four-stage Go Dockerfile

Copy the Dockerfile from section 5.1 into the lab directory. Add `.dockerignore`:

```dockerignore
.git
.vscode
.idea
dist/
bin/
coverage/
*.log
.env
.env.*
```

Do not ignore `go.mod`, `go.sum`, or source files needed for compilation. If a real project has generated files needed for building, retain them as designed.

### Step 5 — Build the test target

```bash
docker context show
docker buildx ls
docker buildx build --progress=plain --target tests .
```

The output should show vertices for `dependencies`, `compile`, and `tests`, corresponding to module download, compilation, and unit tests. If tests fail, the build errors out; fix the source or tests before releasing.

### Step 6 — Build the release image

```bash
docker buildx build --progress=plain \
  --target runtime \
  --platform linux/amd64 \
  --load \
  -t multistage-lab:demo .
```

On an ARM64 machine, you can select `linux/arm64` with a supporting builder. `--load` suits a single-platform image and a builder capable of loading into the local Docker Engine. When using a remote builder or targeting multiple platforms, another output mode/registry may be needed; do not assume every builder can load a multi-arch manifest into every image store.

Building `runtime` references `tests`, so required steps along that path must complete or have valid cache results. Check the output to distinguish `DONE` from `CACHED`.

### Step 7 — Run and inspect the container

```bash
docker run -d --name multistage-lab-003 \
  -p 127.0.0.1:8080:8080 \
  multistage-lab:demo

docker ps --filter name=multistage-lab-003
docker logs multistage-lab-003
docker image inspect multistage-lab:demo
```

If Docker Engine runs on a remote host, host port 8080 belongs to the Engine side, not automatically to the machine running the Docker CLI. When testing from the Engine host, you can query `http://127.0.0.1:8080/health` and `/id`. Port 8080 must be free before running.

Note: the demo app **does not yet include a Dockerfile `HEALTHCHECK`**, because this lesson focuses on stage separation. To add a healthcheck, include a check compatible with the distroless runtime, such as a binary subcommand or orchestrator-level config; do not assume distroless has shell/curl.

Clean up the lab:

```bash
docker rm -f multistage-lab-003
docker image rm multistage-lab:demo
```

Remove only objects created by this lab. Do not run `docker system prune` or clear shared builder caches just to clean up one exercise.

### Step 8 — Prove the test gate actually takes effect

Try editing `TestHealth` to expect `http.StatusCreated` (201) instead of 200, while keeping the application returning 200. Then build target `runtime`:

```bash
docker buildx build --progress=plain --target runtime .
```

This time the build must stop because `go test ./...` fails, assuming the stages and Dockerfile still match the pattern. If the build still succeeds, verify whether `runtime` actually references `tests` or whether tests are being skipped/swallowed.

**Restore the 200 expectation after the experiment.** Do not commit intentionally failing test changes to source control.

## 7. Quality gates: run tests in the Dockerfile or in CI?

There are two main patterns, both valid when properly configured.

### 7.1 Pattern A — Tests as a dependency of the runtime stage

```dockerfile
FROM compile AS tests
RUN go test ./...

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
ENTRYPOINT ["/service"]
```

Advantages:

- When building target `runtime`, the dependency graph includes `tests`.
- Does not rely entirely on callers remembering to run `--target tests`.
- Easy to reuse compile/test stage cache when inputs match.

Trade-offs:

- Running tests can lengthen build output times, especially for slow tests.
- If tests require external services or credentials hard to supply during build stages, the design becomes complex.
- Tests hitting cache will not re-run if inputs/cache keys remain unchanged; periodic CI checks and trusted cache sources are still needed.

### 7.2 Pattern B — CI runs tests before allowing build/push

```mermaid
flowchart LR
    CODE["Commit / PR"] --> TEST["CI job: unit + integration tests"]
    TEST --> GATE{"Pass?"}
    GATE -->|"Yes"| BUILD["CI job: build runtime image"]
    GATE -->|"No"| STOP["Do not release"]
    BUILD --> SCAN["Scan + verify artifact"]
    SCAN --> PUB["Approved push / deploy"]
```

In this pattern, the runtime image **does not strictly need** a dependency edge to a test stage, because the pipeline controls execution order and release conditions. This layout suits integration tests requiring databases, queues, browsers, or multiple services.

Crucially, CI must genuinely **block build/push/deploy jobs** when tests fail, not merely run an independent `tests` job whose failure is ignored.

### 7.3 Combining both patterns

Many projects run unit tests inside a `tests` stage and integration/end-to-end tests in CI against the built application image. A workflow might look like:

1. Build target `tests` or build a test-dependent runtime to verify unit tests.
2. Build the runtime image from the same commit with controlled bases/dependencies.
3. Run the container in a test environment and execute smoke/integration/security tests.
4. Only upon passing quality gates, push/promote the exact tested image digest.

**Do not rebuild a different image under a floating tag and claim it is the tested artifact.** When promoting, track the digest of the image that actually passed quality gates and promote that exact artifact to the next environment.

## 8. BuildKit caching when splitting stages

### 8.1 Why does a dependency stage speed up builds?

Compare two approaches:

**Suboptimal:**

```dockerfile
FROM node:22-bookworm-slim
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Editing application code can change the checksum of `COPY . .`, invalidating `npm ci`'s cache even when the lockfile is unchanged.

**Separating inputs:**

```dockerfile
FROM node:22-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM dependencies AS compile
COPY . .
RUN npm run build
```

When only `src/` code changes and the builder holds matching cache, `npm ci` can typically be reused. When `package-lock.json` changes, reinstalling dependencies is both expected and necessary.

### 8.2 Step result cache and cache mounts are not the same

- **Build step cache:** when inputs/parents match, BuildKit can print `CACHED` and **skip running the command**.
- **`RUN --mount=type=cache`:** when the command still needs to run, tools such as npm/pip/Go can reuse download/build cache directories across builds.
- **External cache:** in CI using ephemeral builders, `--cache-from`/`--cache-to` can fetch/store cache in a registry or supported backend.

Cache mounts are generally **not included in the runtime image**. Builders may evict caches; build commands must succeed even when a cache mount is empty. Never rely on a cache mount as the sole persistent store for required output data.

### 8.3 Reading output to spot cache misses

```bash
docker buildx build --progress=plain --target runtime .
```

Illustrative output:

```text
#5 [dependencies 2/3] COPY go.mod go.sum ./
#5 CACHED
#6 [dependencies 3/3] RUN go mod download
#6 CACHED
#9 [compile 2/2] RUN go build ...
#9 DONE 10.3s
#11 [tests 1/1] RUN go test ./...
#11 DONE 3.8s
```

Timings are illustrative only. From this we can see: dependency inputs did not change so the first two steps cached, while compile/test had fresh work. Do not sum every vertex duration as wall-clock time because BuildKit can execute some steps in parallel.

A step reporting `CACHED` does not prove dependencies are the latest on the Internet or free of CVEs. Separate dependency/base image update policies are required.

### 8.4 When do changes trigger stage rebuilds?

| Change | Usually affected stages | How to limit impact |
| --- | --- | --- |
| Source code edit only | `compile`, `tests`, `runtime` artifact | Copy manifests first, source later |
| Lockfile edit | `dependencies` and all stages built on it | Accept valid rebuild, verify dependencies |
| Base image digest change | Stages built on that base | Pin versions/digests and test updates |
| Test source edit | `tests` and runtime if runtime depends on tests | Reasonable if Dockerfile enforces a unit test gate |
| Unrelated file added to context | Can cause `COPY . .` cache miss | Use `.dockerignore` and scoped `COPY` |
| Fresh CI runner without cache | Many `RUN` steps re-execute | Import controlled caches |
| Changing `--platform` or toolchain | Builds and artifacts for new target | Use explicit builder/platform settings |
| Metadata-only change in final runtime stage | Runtime stage changes, dependencies/build stay cached | Keep unrelated metadata in the final stage |

## 9. Controlling which stages actually get built

### 9.1 BuildKit processes only stages needed for the target

Some authors order stages sequentially:

```dockerfile
FROM node:22-bookworm-slim AS compile
# ... build

FROM compile AS tests
RUN npm test

FROM node:22-bookworm-slim AS runtime
COPY --from=compile /app/dist ./dist
```

And then run:

```bash
docker buildx build --target runtime .
```

They assume `RUN npm test` definitely runs because `tests` precedes `runtime` in the file. **It does not**: `runtime` only needs `compile`; with BuildKit, stage `tests` can be skipped.

To make tests mandatory for target `runtime`, change to `COPY --from=tests ...`, use `FROM tests` where appropriate (being careful not to pull the toolchain into the final image), or use an independent CI gate that genuinely blocks publishing.

### 9.2 Beware of stages holding multiple artifacts

A `tests` stage may contain compilers, test reports, source code, and mock secrets. **Copying from `tests` does not mean copying everything.** Example:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests /out/service /service
```

This transfers only a specific file. Conversely:

```dockerfile
COPY --from=tests / /
```

is risky because it can introduce numerous build/test components into runtime, breaking minimality and causing filesystem conflicts. Do not copy the entire root filesystem from the builder without strict justification and controls.

### 9.3 Debug stages are for operations/troubleshooting only

You can add a `debug` stage off build/runtime for shells or diagnostic tools:

```dockerfile
FROM dependencies AS debug
CMD ["sh"]
```

The debug stage **must not become the default release image**; CI must explicitly pass `--target runtime` and tag artifacts clearly. A `docker build --target debug` command produces an image differing in contents and permissions from the runtime image.

## 10. Multi-platform builds and the boundary between builder and target

### 10.1 Three important variables

In BuildKit, automatic variables support multi-platform builds:

- `BUILDPLATFORM`: the platform running the builder/toolchain.
- `TARGETPLATFORM`: the requested output image platform.
- `TARGETOS` and `TARGETARCH`: OS and architecture components of the target.

Go example:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS compile
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/service ./cmd/service
```

In the runtime stage, do not usually hardcode `--platform=linux/amd64`; let the builder select the matching base image for each target when running `docker buildx build --platform ...`.

### 10.2 Check native dependencies

`CGO_ENABLED=0` does not fit every Go program. For Node/Python/C/C++, verify native addons, shared libraries, and ABIs. You cannot arbitrarily install dependencies for AMD64 and copy the binary into an ARM64 runtime.

Across multiple platforms, builds also maintain separate cache keys/outputs. A build stage succeeding on AMD64 does not guarantee the application runs on ARM64, especially with native modules or OS-specific resources.

### 10.3 Multi-platform builds affect testing

`docker buildx build --platform linux/amd64,linux/arm64 --push ...` can build multiple image variants and push an index to a registry if supported by the builder. Unit tests executed on the build platform do not automatically validate target runtimes. For critical releases, add tests on native runners for each platform or verified test environments.

## 11. Supply chain security in multi-stage builds

### 11.1 Multi-stage reduces runtime components, not automatically making images secure

When copying only binary/dist and production dependencies, runtime typically excludes compilers, test frameworks, and source code. That can reduce the attack surface, yet **does not guarantee**:

- The artifact has no logic vulnerabilities.
- Runtime dependencies contain no compromised packages.
- The base image has no disclosed CVEs.
- The build did not mishandle secrets.
- The image is signed and carries trusted SBOM and provenance.

You must control base image sources, lock dependencies, scan the final image, review container permissions and configuration (user, capabilities, network, volumes), and track patches.

### 11.2 Do not put secrets into a stage assuming they are stripped

Risky example:

```dockerfile
ARG REPOSITORY_TOKEN
RUN echo "$REPOSITORY_TOKEN" > /tmp/token
```

Even if the stage holding the token is not copied into runtime, secrets can leak via logs, metadata, exported registry caches, or other build systems. Never use build args or `ENV` to pass sensitive secrets.

Prefer BuildKit secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/fetch-private-package --token-file /run/secrets/repo_token
```

This is a structural pattern: the illustrative image must actually contain `fetch-private-package` to run. In a real build, secrets are supplied by CLI/CI with minimal scope and never printed to logs.

Additionally, **changing a secret does not automatically change the `RUN` step's cache key**. If outputs depend on private credentials/sources, use a safe invalidation strategy without putting secrets into cache metadata.

### 11.3 Controlling external caches

Registry caches can contain intermediate build stage outputs. Do not treat "the final image has no compiler" as sufficient security when **exporting build-stage cache** to a publicly shared location. Evaluate:

- Cache read/write permissions and trustworthiness of branches/PRs.
- Content that could be stored in caches of earlier stages.
- Retention policies and separation between production environments and untrusted CI.
- Provenance/attestation and ability to verify the final artifact.
- Mitigations against cache poisoning from unapproved jobs.

### 11.4 Runtime user and filesystem permissions

Do not just pick a distroless/non-root base; verify that files, directories, and ports suit the application:

```dockerfile
FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=tests --chown=65532:65532 /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

A build can succeed while runtime fails if the program needs to write `/app`, create sockets, or read root-owned files. Use properly configured writable volumes/directories rather than blindly granting root just to "make it work."

## 12. Measuring optimization effectiveness: look beyond size

### 12.1 Distinguish four metrics

| Metric | Observation command/tool | Pitfall to avoid |
| --- | --- | --- |
| **Wall-clock build time** | CI duration and `--progress=plain` | Do not sum all vertex times since BuildKit can parallelize |
| **Cache hit/miss** | `CACHED`/`DONE` vertices | Do not treat 100% cached as right when dependencies need updating |
| **Image size/layers** | `docker image ls`, `docker image inspect`, `docker image history` | Do not equate disk size with runtime RAM usage |
| **Runtime health** | Run container, `docker logs`, healthchecks/metrics | Small image size does not ensure stable app operation |

When switching from a single-stage Dockerfile to multi-stage, compare before/after under equivalent conditions: same source, lockfile, target platform, equivalent builder/cache state, and equivalent image export method.

### 12.2 Verifying via CLI

```bash
docker buildx build --progress=plain --target tests .
docker buildx build --progress=plain --target runtime --load -t app:runtime .
docker image ls app
docker image inspect app:runtime
docker image history app:runtime
```

`docker image history` shows steps that formed the runtime image, but **does not directly prove a test ran in the current build**; check BuildKit logs/CI gates and corresponding results.

If the image was pushed to a registry via `--push` instead of `--load`, it may not exist in the local image store; use appropriate registry/manifest tools to inspect it.

### 12.3 Analyzing compile and test duration

BuildKit can reuse certain results and run independent stages concurrently. If `RUN npm ci` takes 90 seconds every run, the cause may be a fresh builder, cache invalidation, or package installation. If `RUN npm test` takes a long time, determine whether those are unit tests or integration tests; heavy tests can be moved to CI against real services, yet **never drop quality gates** solely to shorten build time.

## 13. Compose and separating build-time from runtime

Docker Compose can specify a build target:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      target: runtime
    image: example-api:demo
    ports:
      - "127.0.0.1:8080:8080"
```

- `build.target: runtime` selects the stage to output as the service's image.
- `image: example-api:demo` identifies the output image as applied by Compose.
- `ports` publishes a port from host to container in the example. If Engine runs on a remote host, published ports belong to the daemon host.
- `docker compose build` builds the image; `docker compose up -d` creates/starts containers per config; building stages alone does not start a running service.

If the Dockerfile has a `tests` target, CI pipelines can build the test target separately. Do not modify production Compose to run a compiler/source-laden test stage as a production service.

### 13.1 Cases requiring multiple images from the same Dockerfile

The same repository can use one Dockerfile to build:

- `--target tests`: image/target containing the test environment.
- `--target runtime`: application image shipped for deployment.
- `--target debug`: diagnostic image in controlled environments.

Assign explicit tags and push policies to avoid mixing environments. Never allow deployment systems to automatically grab "whichever image is latest" across different targets.

## 14. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Runtime build succeeds despite deliberately failing tests | `runtime` does not reference `tests`, CI does not block release | Inspect DAG and `COPY --from=tests` or fix CI dependency |
| `COPY --from=build` reports `not found` | Misspelled stage name, wrong artifact path, or build failed to produce file | Check `AS ...`, build output, and `COPY` |
| Binary copied fine but fails with `no such file or directory` | Missing dynamic loader/shared library, wrong shebang, different architecture | Inspect dynamic linking, platform, and runtime base |
| `exec format error` at runtime | Artifact built for different CPU/OS than target | Check `TARGETOS/TARGETARCH`, `--platform`, image manifest |
| App runs in build image yet fails in runtime | Runtime lacks CA, timezone, config, assets, or production deps | Verify selectively copied dependencies |
| `npm ci --omit=dev` fails in prod stage | Package lifecycle requires build tools/native deps | Check scripts and ABI, adjust native/dependency build strategy |
| `go mod download` repeats after editing source | `COPY . .` placed before module download or cache missing | Separate manifest/lockfile; check builder/cache |
| Tests take long, slowing every build | Heavy unit tests or integration tests ill-suited to build stage | Measure timings, tier tests, and set separate CI gates where needed |
| `tests` stage missing from logs | BuildKit skipped unreferenced stage | Target `tests` explicitly or add a dependency path from runtime |
| Final image contains compiler and test code | `FROM build AS runtime` or overly broad copy | Start runtime from a separate base; copy only artifacts |
| Build succeeds yet non-root cannot write files | Incompatible UID/GID and permissions | `COPY --chown`, prepare writable dirs/volumes |
| Remote builder misses local cache | Different builder/driver or ephemeral runner | Check `docker buildx ls`, cache import/export |
| `go.sum` not found | Repo lacks file while Dockerfile COPY expects it | Generate valid checksums or adapt stage to real repo |
| Floating image tag causes unexpected build drift | Base image/tag or dependencies updated | Pin digests/lockfiles, control update schedule |
| Cannot run `sh` inside distroless | Runtime has no shell | Debug in a different stage or use external tooling |
| Integration test needs database absent in test stage | Test requires external service Docker build does not provide | Create separate CI/Compose test environment, do not embed DB in runtime |
| Out of memory during compile/test | Builder lacks RAM, high concurrency | Monitor builder resources, tune toolchain and limits |
| Tested artifact differs from released artifact | Pipeline rebuilt a floating tag or used different source/args | Track image digest, build provenance, and promote the same artifact |

### 14.1 Short diagnostic workflow

1. Run `docker buildx build --progress=plain --target runtime ...` to view the stage graph used.
2. Look for **stages not executed** that should have been, especially `tests`.
3. Inspect artifact files at the copy path by building the compile/test target and using appropriate debugging methods; do not arbitrarily alter the runtime image.
4. Check base image, runtime dependencies, file permissions, and target platform when failures appear only after starting the container.
5. Correlate build logs with cache hits, lockfiles, and dependency sources when tests/compiles do not update.
6. Re-run and measure under equivalent conditions before concluding an optimization succeeded.

## 15. Principles for designing a durable multi-stage pipeline

### 15.1 Explicitly define expected outputs of each stage

Before writing the Dockerfile, define the contract:

| Stage | Success condition | Artifact required for next stage |
| --- | --- | --- |
| `dependencies` | Valid lockfile, packages downloaded/installed at exact versions | Module cache, `node_modules`, or build environment |
| `compile` | Build/compile exits 0, artifact exists | Binary or `dist` directory |
| `tests` | Mandatory checks exit 0 | Artifact that passed test gate, CI evidence |
| `runtime` | Exact artifacts copied, user/cmd/runtime deps valid | Runnable deployment image |

Writing down the contract prevents `compile` from accidentally copying stale files, `tests` from testing the wrong source, or `runtime` from copying un-gated artifacts.

### 15.2 Optimize in order of impact

1. **Functional correctness:** artifacts are built from controlled source/dependencies.
2. **Quality gates:** tests and scans are not bypassed.
3. **Proper runtime:** compatible libraries, CAs, assets, permissions, and entrypoint.
4. **Reproducibility:** control base/digest, lockfile, platform, build args.
5. **Speed:** effective COPY ordering and BuildKit caching.
6. **Lean size:** retain only needed artifacts/runtime dependencies.
7. **Operability:** clear logs, metrics, healthchecks, and debugging plans.

Never place "smallest image" ahead of correctness and resilience. An image containing just a binary but missing certificates for TLS connections is useless in production.

### 15.3 Enforce failures intentionally

In build/test stages, a failing command must fail the build. Avoid:

```dockerfile
RUN npm test || true
```

This line lets the build proceed even when tests fail, rendering the quality gate meaningless. If certain tests are allowed to fail, document the classification and policy in CI/reporting rather than swallowing exit codes indiscriminately.

## 16. Self-check questions

1. **What is a multi-stage build?** A single Dockerfile containing multiple stages initiated by `FROM`, able to share artifacts selectively to produce an output image.
2. **Are stages and layers the same thing?** No. A stage is an organizational unit of the build process; images/caches consist of layers and metadata per builder mechanics.
3. **Does `COPY --from=compile` copy the entire filesystem of the compile stage?** No, it copies only the requested paths; copying the entire root is a separate, very risky choice.
4. **Why name stages?** Improves readability and avoids relying on positional stage numbers when modifying the Dockerfile.
5. **Does `--target tests` alter the production runtime image?** No; it instructs the builder to construct the `tests` target. Production builds require their own target and proper release gates.
6. **If runtime copies from `compile` instead of `tests`, are unit tests guaranteed to run?** No. BuildKit can skip the `tests` stage if it is unneeded for the `runtime` target.
7. **In the Node.js pattern, where should `devDependencies` be installed?** In the stage serving build/test; runtime needs only production dependencies and artifacts.
8. **If source changes without changing the lockfile, must dependencies reinstall?** Not necessarily; separate the manifest `COPY` to leverage caching.
9. **Does a cache mount mean the `RUN` instruction is skipped?** No. A cache mount lets tools reuse contents when `RUN` executes; `CACHED` reuses the step result itself.
10. **Why does putting `COPY . .` before `npm ci` easily break caching?** Because any change to source or other files alters the `COPY` checksum, invalidating dependency installation.
11. **Does running the test stage on `BUILDPLATFORM` confirm the `TARGETARCH` binary works?** No; real smoke/integration tests are needed on the target platform.
12. **Why can `scratch` or distroless fail at runtime despite a successful build?** Missing dynamic libraries, CAs, shell, assets, or required permissions.
13. **Does merely using multi-stage builds ensure secrets never leak?** No; build logs, `ARG`/`ENV`, caches, and registries can still retain sensitive data if poorly designed.
14. **Should you copy the entire `node_modules` from build to runtime?** Usually no, because it includes `devDependencies` and may be incompatible; consider a separate production-dependencies stage.
15. **When integration tests need a database, where should they run?** Usually in CI/staging alongside real services, backed by a release-blocking quality gate.
16. **If building target `runtime` shows `CACHED` for the `tests` stage, what does that indicate?** The builder reused the test stage result matching the cache key; not that tests just re-executed.
17. **What must be tracked to reproduce an image?** Base digest/version, manifest/lockfile, source commit, toolchain/platform, build args, and provenance.
18. **When should a runtime image include a compiler?** Only when the workload genuinely requires a compiler in operation and security has been evaluated; most packaged applications do not.

**Key takeaway:** Separating **dependency → compile → tests → runtime** makes Dockerfiles easier to cache, easier to gate for quality, and keeps unnecessary components out of release images. However, **stages only execute when on the target's dependency path**; to enforce tests, either make runtime depend on test outputs or implement a CI gate that genuinely blocks release. Multi-stage optimization must go alongside lockfiles, reliable caches, platform validation, secret protection, and secure operation of the final image.
