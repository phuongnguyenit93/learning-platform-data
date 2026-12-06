# Multi-stage builds separate the compile environment from the runtime environment

When packaging an application into a Docker image, the **compile** environment and the **runtime** environment usually require different things. To build a Go program, you need the Go compiler and build toolchain; to run the compiled executable, you may only need the executable itself along with a few system resources. For a Java application, the build may require Maven and a JDK, while the runtime may only need a JRE. For a frontend, the build needs Node.js and development dependencies, whereas the runtime only needs static files and a web server.

**Multi-stage builds** allow you to describe those environments in **the same Dockerfile**, using multiple `FROM` instructions. Each `FROM` opens a *stage* with its own filesystem and configuration; you can retrieve artifacts from the build stage using `COPY --from=...`, and then create a runtime image containing only what is actually necessary.

This lesson belongs to the **Multi-stage builds** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Mastering multi-stage builds helps design smaller images, reduce runtime dependencies, optimize Dockerfile/BuildKit and cache usage, control users/permissions, reduce the supply chain attack surface, and make troubleshooting easier when deploying with Docker Engine or Docker Compose.

## 1. The problem with single-stage builds

Consider a simple Go Dockerfile:

```dockerfile
FROM golang:1.24-alpine
WORKDIR /app

COPY go.mod main.go ./
RUN go build -o /app/server .

EXPOSE 8080
CMD ["/app/server"]
```

The purpose of the image is to run `/app/server`. However, because the final image is created from `golang:1.24-alpine`, it also includes the Go toolchain, base components provided by the Go image, and build-generated data depending on how the steps are organized. Those things may not be needed while running the server.

Common consequences:

- **Distribution size:** the image must contain many build components that do not participate in executing the application, so it may take more space to pull, store, or transfer between systems.
- **Components and vulnerabilities:** compilers, build utilities, and unnecessary dependencies increase the set of software that must be tracked and patched. Reducing components helps lower the attack surface, but **does not guarantee the image is already secure**.
- **Hard-to-define boundaries:** package download caches, source code, intermediate outputs, and runtime live together in the image filesystem.
- **Hard-to-control permissions:** many build steps require write permissions or powerful tools, whereas runtime usually needs only minimal privileges.
- **Hard-to-control secrets:** if the build process handles credentials improperly, secrets can appear in layers, metadata, or the build cache.

You could create separate images and copy artifacts manually, but that workflow is hard to keep in sync and tends to differ between developer machines and CI. Multi-stage builds bring the steps into **a single declarative Dockerfile**, which is easier to reproduce and leverages the BuildKit backend.

## 2. Multi-stage architecture: multiple FROMs, one runtime artifact

Conceptual example:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

```mermaid
flowchart LR
    A["Build context<br/>go.mod, main.go"] --> B["Build stage<br/>golang + compiler"]
    B -->|"go build"| C["/out/server"]
    C -->|"COPY --from=build"| D["Runtime stage<br/>scratch + /server"]
    D --> E["Release image<br/>without carrying the full toolchain"]
```

The two stages have different responsibilities:

| Stage | Base image | Required components | Goal |
| --- | --- | --- | --- |
| `build` | `golang:1.24-alpine` | Go compiler, source code, dependencies, build tools | Produce the executable file |
| `runtime` | `scratch` (empty base) | Compiled `/server` file | Run the program |

When building the **final stage** (or explicitly specifying target `runtime`), the resulting image contains the filesystem created by the runtime stage and whatever it receives via `COPY --from`; it **does not automatically carry the entire filesystem, compiler, or cache of the build stage**. However, intermediate cache/layers **may still exist in the builder or registry cache**. Their absence from the runtime image does not mean they have been completely deleted everywhere.

### 2.1. What multi-stage builds do and do not do

| Multi-stage builds help | Multi-stage builds do not automatically guarantee |
| --- | --- |
| Separate the toolchain from the runtime | That the image is definitely the smallest possible, because too many artifacts can still be copied |
| Reduce the number of runtime components to maintain | Zero CVEs or application bugs |
| Copy artifacts between stages within the same Dockerfile | That secrets are not exposed in cache, history, logs, or artifacts |
| Use stages by build/test/debug purpose | That test steps ran if the target does not depend on them |
| Leverage BuildKit caching and dependency graph | That every step always runs in parallel or builds are always faster |
| Set separate user, workdir, env, and entrypoint for runtime | That containers deploy with secure permissions if Compose/`docker run` arbitrarily overrides them |

The core point is not **the number of `FROM` instructions**, but **choosing the artifact boundary**: what products the build stage creates and which part of them the runtime stage receives.

## 3. Key syntax: FROM AS, COPY --from, and --target

### 3.1. Naming stages with AS

```dockerfile
FROM golang:1.24-alpine AS build
# ...

FROM alpine:3.21 AS runtime
# ...
```

`AS build` and `AS runtime` assign **reference names to the stages**. These names are neither image names pushed to a registry nor container names.

You can reference a stage by **index** (the first stage is `0`, the second is `1`), for example `COPY --from=0`. However, stage names are easier to understand and less error-prone when adding, removing, or reordering stages in a Dockerfile:

```dockerfile
COPY --from=build /out/server /usr/local/bin/server
```

You should use meaningful names such as `deps`, `build`, `test`, `runtime`, or `debug`, and avoid duplicate or overly vague names.

### 3.2. Where does COPY --from take its source from?

Syntax:

```dockerfile
COPY --from=STAGE_NAME /source/path /dest/path
```

Example:

```dockerfile
FROM alpine:3.21 AS build
WORKDIR /src
RUN mkdir -p /out && echo 'hello' > /out/message.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Here:

- The **source** `/out/message.txt` resides in the filesystem of stage `build`, and the path is resolved from **the root of the source filesystem**, not automatically calculated relative to `WORKDIR /src`.
- The **destination** `./message.txt` resides in stage `runtime`, resolved relative to `WORKDIR /app` as `/app/message.txt`.
- Only the **copied content** appears at the destination. Other files in stage `build` do not come along automatically.
- `ENV`, `WORKDIR`, `USER`, and `ENTRYPOINT` from stage `build` also do not carry over automatically to a runtime stage with an independent base `FROM`.

**Be careful:** `COPY --from` can also reference an external image or a named build context when using the appropriate syntax. If you mistype a stage name, the builder may look for an image with that name instead of the stage you intended; check errors and use consistent naming.

### 3.3. Which stage becomes the final image?

For a Dockerfile with no target specified, the builder normally outputs the **last stage**. The `--target` option selects a different stage as the result:

```bash
# Build the runtime stage at the end
docker build -t app:runtime .

# Only build/export the stage named build
docker build --target build -t app:build-env .

# Explicitly specify the stage intended for release
docker build --target runtime -t app:runtime .
```

In the second command, the `app:build-env` image contains the build stage environment, which **may include the compiler and source code**. Therefore, do not confuse this stage's tag with the production image.

BuildKit can process only those stages that lie in the **target's dependency graph**. Independent stages not needed for the target can be skipped. Therefore, **having a `test` stage in the Dockerfile does not mean it definitely runs** when building `runtime`. If release policy requires tests, there must be a CI step invoking the test target separately or an explicit dependency design.

## 4. Hands-on from scratch: Go binary in a scratch image

Goal: create an HTTP server, build it with the Go toolchain, and run it in a `scratch` runtime image **with no shell/Go compiler**. This lab uses Linux containers, Docker Engine, standard BuildKit, and an available host port `18084`.

### 4.1. Create the source code

Directory structure:

```text
multi-stage-demo/
├── Dockerfile
├── .dockerignore
├── go.mod
└── main.go
```

Contents of `go.mod`:

```text
module example.com/multi-stage-demo

go 1.24
```

Contents of `main.go`:

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintln(w, "ok")
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        _, _ = fmt.Fprintln(w, "hello from multi-stage runtime")
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", mux))
}
```

The application opens port `8080` on the container's appropriate interfaces and writes startup logs to stderr. It uses no external libraries beyond the standard library, requires no shell, does not write files to the filesystem, and does not need to make outbound HTTPS calls.

### 4.2. Complete Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: compile environment
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY main.go ./

RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux go build \
      -trimpath -ldflags="-s -w" -o /out/server .

# Stage 2: runtime environment
FROM scratch AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/app/server"]
```

Step-by-step explanation:

1. `# syntax=docker/dockerfile:1` selects the Dockerfile frontend compatible with the BuildKit features used in the example.
2. `golang:1.24-alpine` is only used for compiling. Programs such as `go` do not need to be copied to the runtime stage.
3. `COPY go.mod` and `COPY main.go` bring in the exact inputs of the program. For an example with no external dependencies, a `go mod download` step is not needed.
4. `RUN --mount=type=cache,target=/root/.cache/go-build` creates a BuildKit cache mount for Go build data; the mount's contents **do not become files in the runtime image**.
5. `CGO_ENABLED=0` builds a Go binary that does not require a C runtime for this pure-Go code case; `-trimpath` and `-ldflags="-s -w"` strip some path/debug information from the executable.
6. `FROM scratch AS runtime` starts from an empty filesystem: there is no `/bin/sh`, package manager, CA certificates, or user database unless added.
7. `COPY --from=build /out/server /app/server` transfers only the executable. `WORKDIR /app` creates/sets the working directory, while the executable is invoked by its **absolute path** to avoid ambiguity.
8. `USER 65532:65532` requests running with a non-root UID/GID. Since the app does not need to write to the filesystem and port `8080` is not a privileged port by default on Linux, this is an appropriate configuration for the example.
9. `EXPOSE 8080` is only metadata describing the container's port; it **does not automatically publish** the port to the host.

This is an example particularly suited to `scratch`; real applications may need dynamic libraries, CA certificates, timezones, system data, or diagnostic tools. Do not switch every runtime image to `scratch` without checking dependencies first.

### 4.3. Exclude unnecessary inputs with .dockerignore

```dockerignore
.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/tmp
**/dist
**/*.log
```

With `docker build ... .`, the context is the current directory. `.dockerignore` helps limit the data sent to the builder, especially when building in CI or with remote BuildKit. This list is only an example; you must verify that exclusions do not drop files actually needed by the project.

Multi-stage builds **do not replace** `.dockerignore`: if secrets are sent into the build context, or written to cache/logs in the build stage, the runtime stage not copying the secrets does not eliminate all security risks.

### 4.4. Build and inspect the result

Inside the `multi-stage-demo` directory:

```bash
docker build --progress=plain \
  --target runtime \
  -t multi-stage-demo:1.0 .

docker image inspect \
  -f 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}}' \
  multi-stage-demo:1.0

docker image history multi-stage-demo:1.0
```

The expected inspect output has fields similar to:

```text
User=65532:65532 WorkDir=/app Entrypoint=["/app/server"]
```

`docker image history` helps observe metadata of steps related to the runtime image, but **it is not a complete security audit** and does not show every file/cache still residing in the builder.

Depending on BuildKit output, some steps may be labeled `CACHED` if previously built with matching inputs. A cached build does not prove every step re-executed.

### 4.5. Run the container and verify the service

```bash
docker run -d \
  --name multi-stage-demo \
  --restart=no \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 127.0.0.1:18084:8080 \
  multi-stage-demo:1.0

curl -fsS http://127.0.0.1:18084/healthz
curl -fsS http://127.0.0.1:18084/
docker logs --tail 20 multi-stage-demo
```

The HTTP calls are expected to return respectively:

```text
ok
hello from multi-stage runtime
```

The `--read-only`, `--cap-drop=ALL`, and `--security-opt=no-new-privileges` options illustrate privilege reduction **for a simple application that does not need to write files**. Real applications must be tested appropriately for their mount, temporary directory, user, and capability requirements.

If the Docker daemon runs on a remote host, port `18084` is published on **the daemon's host**; `127.0.0.1` on the machine running the CLI does not necessarily reach that host.

### 4.6. Verify the runtime image has no shell

```bash
docker exec multi-stage-demo /bin/sh
```

The command may return an error such as:

```text
exec: "/bin/sh": stat /bin/sh: no such file or directory
```

This is the **expected** result for a `scratch` image: there is no shell, not a dead server. Verify again:

```bash
docker ps --filter name=multi-stage-demo
docker logs --tail 20 multi-stage-demo
curl -fsS http://127.0.0.1:18084/healthz
```

To troubleshoot a container without a shell, prefer `docker inspect`, `docker logs`, `docker top`, `docker stats`, and a separate tooling container rather than adding a shell to the production image solely for investigation.

### 4.7. Controlled cleanup

```bash
docker rm -f multi-stage-demo
docker image rm multi-stage-demo:1.0
```

Only remove objects created by this lab itself; do not run `docker system prune` on a shared machine or production host to "clean cache" without assessing the impact.

## 5. Inspecting the build stage separately with --target

Multi-stage builds do not remove the ability to diagnose compilation errors. When needed, build the **build stage** into a temporary image for inspection:

```bash
docker build --target build -t multi-stage-demo:build-env .

docker run --rm --entrypoint /bin/sh \
  multi-stage-demo:build-env \
  -c 'go version; ls -l /out/server'
```

The `build` stage uses Alpine, so it has `/bin/sh`; the `runtime` stage from `scratch` does not. `--target build` can be used in CI to measure build times, inspect artifacts, or troubleshoot errors in the build stage.

**Do not accidentally push the `build-env` image to the production registry**: it contains the compiler, source code, and possibly much more intermediate data than the runtime image. If you want to push only the runtime image, use explicit tags and targets:

```bash
docker build --target runtime -t myapp:runtime .
```

The name `myapp:runtime` here is only an example. When you have multiple stages for test/lint/debug, naming them by purpose helps CI select the right target.

## 6. Variants in real-world projects

### 6.1. Node.js/TypeScript: build dependencies differ from runtime dependencies

TypeScript applications typically require the compiler/devDependencies to generate `dist/`, whereas the runtime only needs Node.js, production packages, and the built JavaScript files.

Illustrative example for a project with `package.json`, `package-lock.json`, an `npm run build` script, and output `dist/server.js`:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
RUN npm run build

FROM node:22-alpine AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY --from=prod-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY package.json ./package.json

USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Explanation:

- `deps` installs all dependencies needed for compilation/testing.
- `build` inherits `deps` and produces the `dist` artifact.
- `prod-deps` installs **only the dependencies needed at runtime** according to the lockfile.
- `runtime` contains the Node runtime, `dist`, production `node_modules`, and the required manifest.
- `USER node` avoids running the application as root, provided every directory and file the application needs to write to has appropriate permissions.

This example **does not produce a distroless runtime image** and still includes the Node.js/runtime base, but it avoids bringing the TypeScript compiler, devDependencies, and source code into the final image. Do not forget `.dockerignore` to exclude the host's `node_modules`, `.env` files, `.git`, and inappropriate build outputs.

In real projects, dependencies with native modules and install scripts may require compatible system libraries at build/runtime; `npm ci --omit=dev` does not guarantee every package runs automatically on every platform.

### 6.2. Java: JDK/Maven for build, JRE for runtime

Generalized pattern:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/myapp.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

`myapp.jar` is an **illustrative artifact name**; replace it with the exact name configured in `pom.xml`. The runtime stage contains the JRE rather than Maven and all source code. Whether to remove `-DskipTests` or run tests separately depends on pipeline policy; in production, tests should be run in a verified CI step rather than skipped by default.

### 6.3. Static frontend: Node builds, Nginx serves

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
EXPOSE 80
```

The final image runs Nginx instead of Node.js. `/app/dist/` is only accurate if the frontend build tool outputs artifacts there; other frameworks may use `build/`, `.next/`, or require a server-side runtime. Do not blindly apply the static Nginx pattern to an application that requires server-side rendering.

**How to choose:** the build stage uses tools appropriate for the ecosystem; the runtime stage uses a **small yet compatible runtime with all necessary components**, not necessarily `scratch`.

## 7. Improving performance and caching with BuildKit

Multi-stage builds only unlock cache benefits when instruction ordering and dependencies are organized sensibly.

### 7.1. Copy dependency manifests before source code

Example for Node.js:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
```

When only `src/` changes, the `npm ci` step can usually be served from cache if the manifest/lockfile, Dockerfile, base image, and related inputs remain unchanged. If you put `COPY . .` **before** `RUN npm ci`, changing any file in that copied set can invalidate the dependency installation cache.

For Go, Java, or Rust, you should also separate manifest/lockfile handling from copying source code according to the project structure; determine the inputs of each operation so caching works accurately.

### 7.2. Cache mounts are not runtime layers

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server .
```

The contents of the cache mount assist subsequent compilations when the `RUN` step needs to re-execute; they **are not automatically copied into the runtime stage**. This differs from the layer cache, where the builder can skip an entire operation when inputs/metadata match.

| Cache type | Role | Things to note |
| --- | --- | --- |
| Layer/instruction cache | Reuse the result of a build operation | Depends on inputs, command, platform, base image, and builder |
| `RUN --mount=type=cache` | Store downloaded package/compilation data for reuse across re-runs | Do not treat mount contents as mandatory data for the runtime image to work |
| External cache from Buildx | Transfer cache across jobs/runners | Requires backend support, permissions, and proper retention |
| Multi-stage artifact reuse | Multiple targets share an input stage | Only reused if dependencies/configuration/cache keys allow |

Do not overuse forced caching in ways that cause build steps to miss dependency updates from the network: pinning dependencies, using lockfiles, and controlling cache invalidation are prerequisites for accurate and reproducible builds.

### 7.3. BuildKit only processes necessary stages when appropriate

```dockerfile
FROM alpine:3.21 AS docs
RUN echo "docs" > /docs.txt

FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

Stage `docs` is not referenced by `runtime`. BuildKit can skip that stage when only building target `runtime`, avoiding unrelated work. **If you want to generate and check documentation, you must build target `docs` separately** or add a corresponding pipeline step.

One benefit of multi-stage builds is creating **multiple targets with clear responsibilities**, not making every target run automatically on every `docker build`.

## 8. Security: separating the toolchain is necessary but not sufficient

### 8.1. Do not put secrets into the image or build cache

The approaches below are unsuitable for passing secrets:

```dockerfile
# UNSAFE example
ARG TOKEN
ENV API_TOKEN=$TOKEN
COPY private.key /tmp/private.key
RUN rm /tmp/private.key
```

Secrets can leak through image metadata, build history, logs, old layers, or cache, even if the runtime stage does not copy those files. **Do not use the example above with real secrets.**

When a build step needs a token, BuildKit provides secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

The CLI passes the secret from an authorized source, separate from the build context:

```bash
docker build \
  --secret id=build_token,src=/safe/path/build-token.txt \
  --target build \
  -t secret-check:local .
```

This is illustrative syntax: `/safe/path/build-token.txt` is a placeholder, not an existing file. A secret mount is only present for the granted `RUN` step; however, malicious build code can still intentionally print or copy the secret. Only run trusted builders, Dockerfiles, dependencies, and scripts; control CI and registry permissions.

### 8.2. Smaller runtimes have benefits and trade-offs

| Runtime choice | Advantages | Limitations to account for |
| --- | --- | --- |
| `scratch` | Empty base, minimizes default components | Must bring all executables, libraries/resources yourself; no shell |
| Language-appropriate Distroless | Contains only essential runtime/dependencies, limits OS utilities | Limited in-container troubleshooting and tool installation; must match exact version/runtime |
| Alpine | Small, includes `sh`/BusyBox for inspection; uses musl libc | Some binaries or dependencies built for glibc may be incompatible |
| Debian/Ubuntu slim | Broad compatibility with certain libraries, convenient runtime administration | Usually larger than the most minimal images, requires managing system updates |

**Do not choose an image based solely on MB size.** Consider libc compatibility, CA certificates, timezone, DNS/user lookup, permissions, base image update policy, SBOM, and the organization's debugging needs.

### 8.3. Non-root runtime and read-only filesystem

The runtime stage should configure an explicit user:

```dockerfile
FROM scratch AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server
USER 65532:65532
ENTRYPOINT ["/app/server"]
```

However:

- `WORKDIR` creating a directory **does not imply a non-root user can write to it**.
- `COPY --chown=UID:GID` may be needed if the application must write to copied directories/files, while keeping the writable scope limited.
- `--read-only` at runtime does not automatically make volumes and bind mounts read-only; inspect `.Mounts`.
- Privileges such as capabilities, seccomp, user namespaces, networking, resource limits, and Docker socket access must still be reviewed.
- An image can still contain vulnerabilities in the application binary or copied libraries even without a package manager.

Multi-stage builds help **reduce the components required at runtime**, not replace host-level and runtime container security controls.

### 8.4. Provenance and supply chain control

When building production images, determine:

- How are base images/build stages pinned by tag/digest and updated under a controlled process?
- Are toolchains, dependency manifests, and lockfiles stored/verified in source control?
- With what digest is the runtime image exported, and is it scanned/tested before release?
- Does CI run the `runtime` target properly rather than `build` or `debug`?
- Are SBOM, provenance/attestation, or image signing required by the organization?
- Are remote builders/caches controlled for access and retention to avoid holding sensitive data?

**Remember:** not finding a compiler in the runtime image only proves the compiler is absent under that observation method; it **does not prove the entire build chain, binary, or cache is secure**.

## 9. Multi-platform builds with multi-stage

When you need to release an image for `linux/amd64` and `linux/arm64`, both the build and runtime stages must produce artifacts compatible with the **target platform**.

For pure Go without a C runtime, you can use target variables automatically provided by BuildKit:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server .

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Explanation:

- `$BUILDPLATFORM` selects the toolchain matching the build worker's platform when supported by the frontend/BuildKit.
- `TARGETOS` and `TARGETARCH` describe the output OS/architecture; `ARG` must be declared in the stage to use them inside `RUN`.
- The Go compiler can cross-compile this example application using `GOOS`/`GOARCH`, avoiding running a compiler of the target architecture in some cases.
- The runtime stage is exported for each target platform as Buildx processes each target platform.

Example to **run only when you have permission to push to a registry**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target runtime \
  -t registry.example.com/team/multi-stage-demo:1.0 \
  --push \
  .
```

The registry address above is a placeholder. The builder must support the appropriate multi-platform workflow; for other languages, QEMU/binfmt, architecture-native workers, or language-specific cross-compilation mechanisms may be required. **Not every program can use the same binary across all architectures.**

With the `docker-container` builder, a successful build may not automatically export to the local image store unless an exporter is specified. When testing a **single-platform** image locally, consider `--load`; when releasing a multi-platform image index, `--push` to a registry is a common choice. Local image store multi-platform behavior also depends on the Docker Engine backend and version.

## 10. Troubleshooting: when multi-stage builds do not behave as expected

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `COPY --from=build` reports file not found | Artifact created at a different path or build step failed | Check `RUN go build -o ...`, use `--target build` to inspect output |
| Builder tries to pull image `build` from registry | Referenced stage name is misspelled or not declared properly | Read `AS ...` names, `COPY --from=...`, check spelling |
| Final image still contains compiler | Exporting stage `build` or runtime base still includes toolchain | Check `docker build --target runtime`, `docker image inspect`, Dockerfile |
| `exec format error` when running binary | Binary built for wrong CPU/OS | Check `GOOS`/`GOARCH`, `--platform`, image manifest |
| `no such file or directory` even though binary exists in image | Missing dynamic loader/libraries or wrong shebang/path | Check binary linkage, base image, `ENTRYPOINT`, `COPY` |
| `Permission denied` when application writes files | Runtime user lacks permissions on directory or mount | Check `USER`, owner/mode, `ReadonlyRootfs`, `.Mounts` |
| Using `scratch`, outbound HTTP fails with CA error | Image lacks required trust store | Provide appropriate CA from a trusted source or use a runtime base with CAs |
| `docker exec ... sh` fails | Minimal runtime image has no shell | Observe via logs/inspect/stats; debug with an authorized helper |
| `test` stage skipped | Runtime target does not depend on test stage | Add explicit CI build/test target step |
| Edited source but no new output appears | Cache or running an old image/container | Check `docker build --progress=plain`, image ID, deploy target |
| Build stage configuration is missing at runtime | Runtime stage uses an independent base and metadata | Redeclare required `WORKDIR`, `USER`, `ENV`, port, entrypoint |
| Runtime image is small but fails with missing dependency | Only copied binary, forgot required libraries/certificates/config | Check actual dependencies, selectively add missing pieces |
| Build succeeds but `docker image ls` does not show tag | Separate builder did not export local image | Use `--load` for single-platform builds or `--push` when releasing |
| Dockerfile contains build secrets, absent in final image | Insufficient to conclude secrets are safe | Check stages/cache/logs/registry, use BuildKit secret mounts |

### 10.1. Verification workflow applicable to CI

```bash
# Inspect CLI and builder
docker version
docker buildx version
docker buildx ls

# Explicitly build the release target
docker build --progress=plain --target runtime -t app:release .

# Inspect image metadata
docker image inspect app:release \
  -f 'User={{.Config.User}} Entry={{json .Config.Entrypoint}} WorkDir={{.Config.WorkingDir}}'

# Test-run artifact with a container, if the image has a compatible entrypoint
docker run --rm app:release

# Inspect logs if the container was run in the background separately
docker ps -a
```

The command `docker run --rm app:release` here only illustrates a **job that exits**, not a template for an indefinitely running web server, because the terminal remains attached to the process. For a web service, run with `-d`, bind ports, call the health endpoint, and clean up the container after verification.

### 10.2. When comparing image sizes

```bash
docker image ls
docker image inspect -f '{{.Size}}' multi-stage-demo:1.0
docker image history multi-stage-demo:1.0
```

A `scratch` image containing only the binary can be significantly smaller than an image carrying the toolchain. However, the byte count shown by `docker image ls` and `inspect` is not the total system storage spent to build it; layers may be shared, builder cache may be large, and registries use compression/different storage formats.

You should evaluate **distribution artifact size, build speed, pull speed, startup time, runtime compatibility, and observability**, rather than just a single MB number.

## 11. Self-check questions

1. **What problem do multi-stage builds solve?** Separating compile/test/build environments from the runtime image, carrying only necessary artifacts and dependencies into the final stage.
2. **Is `AS build` the name of an image that gets pushed?** No. It is a stage name inside the Dockerfile.
3. **Where does `COPY --from=build /out/server /server` take the file from?** From `/out/server` in the `build` stage's filesystem, placing it into the current stage.
4. **Does `WORKDIR /src` in the build stage automatically apply to a runtime stage from `scratch`?** No. Each stage has its own configuration based on its base and instructions.
5. **Does `docker build --target build` create a minimal release image?** Not if the build stage carries the toolchain; that target is meant for inspection/compilation.
6. **Does placing a test stage in a Dockerfile guarantee tests run when building runtime?** No. You must execute the test target in the pipeline or establish an explicit dependency.
7. **Why can a `scratch` image run a Go program but fail to run `sh`?** Because the Go binary was copied in, whereas a shell was not packaged.
8. **Why does the same Dockerfile run on `amd64` yet fail with `exec format error` on `arm64`?** The binary artifact may be for the wrong architecture; you must select the right platform and cross-compile properly.
9. **Does the absence of `.env` in the runtime stage prove secrets were never exposed?** No. Secrets may already exist in the build context, cache, other layers, or logs.
10. **Does a cache mount automatically make its contents appear in the runtime image?** No; you must copy the appropriate artifacts if you want to keep outputs.
11. **For TypeScript, is the compiler needed at runtime if only running `dist/server.js`?** Usually no; you need the Node runtime and compatible production dependencies.
12. **To build multi-platform images for deployment via a registry, which output option is used?** Typically `docker buildx build --platform ... --push` on a supported builder and registry.
13. **Does a smaller multi-stage image guarantee fewer/no CVEs?** No; the binary, runtime libraries, base image, configuration, and updates still require inspection.

## Official documentation

- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `FROM AS`, `COPY --from`, target stages, and differences in how BuildKit processes stages.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): syntax for `FROM`, `COPY`, `WORKDIR`, `USER`, `CMD`, `ENTRYPOINT`.
- [Docker Docs – BuildKit](https://docs.docker.com/build/buildkit/): solver, cache, dependency graph, and build backend.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): cache mounts, dependency copy ordering, and outputs.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts and avoiding putting credentials into layers.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): cross-platform strategies and image export methods.
- [Docker Docs – Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): verifying metadata of the final artifact.

**Mental model:** **The build stage holds the compiler and inputs**, producing artifacts in its filesystem; **the runtime stage starts from a separate base**, receiving only selected artifacts via `COPY --from`. `--target` decides which stage outputs the result, BuildKit handles dependencies/caching, and Docker CLI/Buildx decides whether the image goes to the local store or a registry. When deploying, verify the exact target, platform, user, runtime dependencies, secrets, and actual execution results rather than looking only at image size.
