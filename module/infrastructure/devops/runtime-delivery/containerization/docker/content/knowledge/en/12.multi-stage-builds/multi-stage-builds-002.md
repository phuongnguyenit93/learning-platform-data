# Naming stages and copying outputs with COPY --from

In a Dockerfile, you may need a compiler to produce a binary, a Node.js toolchain to compile a frontend, or dependencies used only for testing. However, when deploying an application to production, the container typically **does not need all the tools used to build the application**. Installing everything into a single image easily brings along redundant libraries, intermediate data, compilers, and an unnecessary attack surface.

**Multi-stage builds** allow you to define multiple build environments within the same Dockerfile and **transfer only the necessary artifacts** between them. The two core syntaxes are **`FROM ... AS <stage-name>`** to name a stage and **`COPY --from=<stage-name>`** to copy outputs from one stage to another.

This lesson belongs to the **Multi-stage builds** chapter in the Docker module, connecting knowledge of Dockerfiles, BuildKit/Buildx, images/layers, caching, size optimization, and supply chain security. The focus is on understanding *which stage produces an artifact, which stage needs that artifact, and exactly what gets copied*.

## Learning objectives

After this lesson, you can:

1. Write a Dockerfile with multiple `FROM` instructions and name stages clearly using `AS`.
2. Use `COPY --from` to pull files or directories from a named stage, distinguishing stage names from stage indices and external image names.
3. Explain that the source path is resolved from **the root filesystem of the source stage**, while a relative destination path depends on the `WORKDIR` of the receiving stage.
4. Identify what `COPY --from` carries over and what it does not: files, permissions, `ENV`/`CMD`/`ENTRYPOINT` settings, build packages, volumes, and caches.
5. Practice with a self-contained Dockerfile having an artifact-producing stage, a verification stage, and a runtime stage; build individual stages using `--target`.
6. Apply the build/runtime pattern to Node.js, Go, and CI, while recognizing common mistakes and security risks.

## 1. Why name stages?

A Dockerfile can contain **multiple `FROM` lines**. Each line starts a new build stage with a chosen base image or parent stage. A stage has its own filesystem and configuration state; not every change in an earlier stage automatically appears in a later stage.

Basic structural example:

```dockerfile
FROM golang:1.24-alpine AS build
# Compile source code into /out/app

FROM alpine:3.21 AS runtime
COPY --from=build /out/app /usr/local/bin/app
CMD ["/usr/local/bin/app"]
```

Here:

- `build` is a **stage name**, not the final image name.
- `runtime` is the last stage, producing the default image when building this Dockerfile without specifying `--target`.
- `COPY --from=build` grabs a file from stage `build`'s filesystem into stage `runtime`'s filesystem.
- The compiler and build files are **not automatically copied** into runtime; only what the runtime stage creates or copies in is present in the runtime image.

> The example above only illustrates structure. To actually run, the build stage must contain source code and create `/out/app`; the hands-on section below provides a self-contained Dockerfile that does not require a Go repo.

```mermaid
flowchart LR
    S["Source code + dependencies"] --> B["Build stage<br/>Compiler, toolchain, build output"]
    B -->|"COPY --from=build /out/app"| R["Runtime stage<br/>Lightweight image + application"]
    R --> I["Release image"]
    T["Test stage"] -. "Can verify artifact" .-> R
```

A Dockerfile can define multiple stages for building, testing, packaging, and exporting artifacts, but **the resulting image depends on the stage selected as the target**. Naming stages clarifies roles and lets you refactor the Dockerfile with less dependence on instruction position.

## 2. Stage naming syntax with `AS`

Basic form:

```dockerfile
FROM base-image AS stage-name
```

Example:

```dockerfile
FROM node:22-alpine AS dependencies
FROM dependencies AS build
FROM nginx:stable-alpine AS runtime
```

The stages in the example serve different roles:

| Stage name | Author-defined convention | Notes |
| --- | --- | --- |
| `dependencies` | Prepare dependencies used for building | Can be inherited by another stage or have files copied from it |
| `build` | Produce compiled files, packages, static assets | May depend on the `dependencies` stage |
| `test` / `verify` | Check outputs before release | Only runs if selected or inside the dependency graph |
| `runtime` / `final` | Smallest image sufficient to serve the application | Usually the release target |

A stage name is an **alias inside the Dockerfile**, not a Docker image pushed to a registry. You cannot simply run `docker run build` just because `AS build` exists. To obtain an image from any stage, use `docker build --target build -t name:tag .`.

### Stage names vs. stage indices

Even without names, stages have zero-based index ordering starting at **0**:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /out && echo hello > /out/message.txt

FROM alpine:3.21
COPY --from=0 /out/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

`--from=0` pulls data from the first stage. This works, but breaks easily when adding or reordering `FROM` lines.

The same example with descriptive names:

```dockerfile
FROM alpine:3.21 AS producer
RUN mkdir -p /out && echo hello > /out/message.txt

FROM alpine:3.21 AS runtime
COPY --from=producer /out/message.txt /message.txt
CMD ["cat", "/message.txt"]
```

**Recommendation:** prefer `COPY --from=producer` over `COPY --from=0`. Adding a verification stage at the top of the Dockerfile will no longer shift the index used by `COPY`.

Choose short, clear, non-duplicate names; avoid names that might be confused with external images or named build contexts.

## 3. What does `COPY --from` actually copy?

Syntax:

```dockerfile
COPY --from=<source> <source-path> <destination-path>
```

In the usual case, `source` is a **declared stage name** or **stage index**. Docker/BuildKit reads files and directories present in the source stage's filesystem and places them into the destination stage.

Example:

```dockerfile
FROM alpine:3.21 AS compiler
WORKDIR /workspace
RUN mkdir -p /out && printf 'release-v1\n' > /out/version.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=compiler /out/version.txt ./version.txt
CMD ["cat", "/app/version.txt"]
```

That `COPY` instruction is interpreted as:

- **Source:** `/out/version.txt` inside the `compiler` stage's filesystem.
- **Destination:** `./version.txt` resolved under `WORKDIR /app` of the `runtime` stage, becoming `/app/version.txt`.
- **Result:** the runtime image contains `/app/version.txt`; changes in `/workspace` and all other data in the compiler stage do not move over to the runtime stage.

### Source paths resolve from the source stage's root filesystem

This is a common point of confusion. In `COPY --from=compiler`, the source path is resolved **from the root of the source filesystem**, not from the `compiler` stage's `WORKDIR`.

If the compiler stage runs:

```dockerfile
WORKDIR /workspace
RUN printf 'data\n' > output.txt
```

then the file's actual path is `/workspace/output.txt`. The explicit copy command is:

```dockerfile
COPY --from=compiler /workspace/output.txt /app/output.txt
```

Do not assume that `COPY --from=compiler output.txt ...` automatically reads from `/workspace` just because the source stage set `WORKDIR /workspace`.

### Copying an entire directory

```dockerfile
COPY --from=build /out/static/ /usr/share/nginx/html/
```

The intent is to transfer static files from `/out/static/` into Nginx's serving directory. Check trailing slashes `/`, actual paths, and directory contents so you do not accidentally create an extra nested directory level or place artifacts in the wrong location.

If the source does not exist, the build stops with an error related to `COPY` or input checksums. **`COPY --from` does not execute compile commands automatically**; the source stage must have already produced the artifact before the target stage copies it.

### Image metadata is not copied with files

The following table helps avoid confusion:

| Item in the source stage | Carried over by `COPY --from`? |
| --- | --- |
| Selected file or directory | **Yes** |
| Contents of other files outside the copied source | **No** |
| File permissions/ownership per COPY mechanics and options used | **Relevant attributes are handled**, controllable via `--chown`/`--chmod` |
| `ENV` of the source stage | **Not automatically copied** |
| `CMD` / `ENTRYPOINT` of the source stage | **No** |
| Packages installed in the source stage outside the copied path | **No** |
| Build cache of the source stage | **Does not** become runtime cache of the target image |
| Volumes and external data outside the image | **No** |
| Running process information or container logs | **No** |

This has two important consequences: the runtime stage must declare its own `USER`, `WORKDIR`, `ENV`, `ENTRYPOINT`, and needed dependencies; and copying a binary **does not guarantee** the binary can run if it depends on dynamic libraries absent from the target image.

## 4. Is a multi-stage build "merging images"?

No. A multi-stage build does not simply merge the entire filesystems of stages. Each `FROM` line creates a stage with its own base image and set of operations. A Dockerfile creates a **dependency graph** across stages through `FROM previous-stage`, `COPY --from=stage`, or similar references.

```mermaid
flowchart TD
    A["FROM node AS deps"] --> B["RUN npm ci"]
    B --> C["FROM deps AS build"]
    C --> D["RUN npm run build"]
    D -->|"COPY --from=build /app/dist"| R["FROM nginx AS runtime"]
    R --> IMG["Production image"]
    Q["FROM deps AS tests"] --> TEST["RUN npm test"]
    B --> Q
    TEST -. "Not automatically a dependency of runtime" .-> IMG
```

In the diagram, the `tests` branch does not automatically become a prerequisite for the `runtime` branch. If you want to enforce testing before release, CI must run and check the test target, or the dependency graph must be designed so the final stage requires an output that only exists after a successful verification step.

With current BuildKit, stages unrelated to the selected target typically **do not need to execute**. Thus, placing `FROM tests` in the Dockerfile does not by itself prove that tests ran when building the final image.

### Inheriting a stage via `FROM stage` vs. `COPY --from`

These two syntaxes are often confused:

```dockerfile
FROM base AS build
```

Stage `build` **starts from the resulting filesystem and configuration of stage `base`** and continues adding its own operations.

By contrast:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=build /out/app /usr/local/bin/app
```

Stage `runtime` starts from **Alpine**, then copies only the selected file from `build`. It **does not inherit** the entire toolchain, libraries, and configuration of the build stage.

If your goal is a lean runtime, use `COPY --from` with a controlled set of artifacts, rather than `FROM build AS runtime` and hoping the compiler disappears.

## 5. Self-contained lab: three stages and one artifact

This experiment runs without **needing to create source code outside the Dockerfile**. It requires Docker Engine or Docker Desktop running Linux containers and permission to pull `alpine:3.21` if not already cached locally. The commands use Bash/WSL syntax; on PowerShell you can enter them on a single line.

Create a lab directory and a `Dockerfile` with these contents:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: produce artifact.
FROM alpine:3.21 AS producer
WORKDIR /workspace
RUN mkdir -p /out \
    && printf 'Hello from named stage\n' > /out/message.txt

# Stage 2: verify artifact.
FROM producer AS verify
RUN test -s /out/message.txt \
    && grep -q 'named stage' /out/message.txt

# Stage 3: runtime receives only the verified file.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=verify /out/message.txt ./message.txt
CMD ["cat", "/app/message.txt"]
```

Order of operations:

- `producer` creates `/out/message.txt`. `WORKDIR /workspace` does not affect the absolute path `/out/...`.
- `verify` starts from `producer`'s output; it checks that the file exists, is non-empty, and contains the expected string.
- `runtime` starts from a fresh Alpine image and copies only `message.txt` from stage `verify`.
- Because `runtime` copies from `verify`, BuildKit must build stage `verify` before completing the final image. If `verify` fails, the final build fails.

### 5.1. Build the final image

Run inside the directory containing the Dockerfile:

```bash
docker build --progress=plain -t multi-stage-lab:runtime .
docker run --rm multi-stage-lab:runtime
```

Expected output:

```text
Hello from named stage
```

By default, Docker builds the **last** stage if `--target` is omitted. In this example, that is `runtime`.

Check which files appear in runtime:

```bash
docker run --rm multi-stage-lab:runtime \
  sh -c 'ls -l /app/message.txt; test ! -e /out/message.txt && echo "No build directory"'
```

The container has `/app/message.txt` but does not automatically have `/out/message.txt`: the runtime stage only copied the file into the new path without carrying over the verify stage's entire filesystem.

### 5.2. Build only the producer stage

```bash
docker build --progress=plain \
  --target producer \
  -t multi-stage-lab:producer .
```

Try reading the file:

```bash
docker run --rm multi-stage-lab:producer cat /out/message.txt
```

The `--target producer` flag builds an image from the producer stage's output, useful for inspecting artifacts before they enter runtime. It does not prove that the verify stage executed.

### 5.3. Build and test only the verify stage

```bash
docker build --progress=plain \
  --target verify \
  -t multi-stage-lab:verify .

docker run --rm multi-stage-lab:verify cat /out/message.txt
```

If you change `grep -q 'named stage'` to a non-existent string, the `RUN` instruction in the verify stage will return a non-zero exit code, and building the verify target will fail. Since the runtime image copies from verify, building runtime cannot succeed on top of a failing verify either.

### 5.4. Compare image configurations and histories

```bash
docker image history multi-stage-lab:producer
docker image history multi-stage-lab:runtime

docker image inspect multi-stage-lab:runtime \
  --format '{{json .Config.Cmd}}'
```

You will see that the runtime target has the `CMD` declared by the final stage, not a setting inherited from producer. History and size reflect the final image, not a simple sum of every stage.

Clean up the lab images when no longer needed:

```bash
docker image rm \
  multi-stage-lab:producer \
  multi-stage-lab:verify \
  multi-stage-lab:runtime
```

If an image is still used by a container, Docker may refuse to remove it. Do not use options that force-delete other system resources just to finish the lab.

## 6. Using `--target` to debug and test stages

`--target` is an option on `docker build` and `docker buildx build` to specify which stage the builder should output.

Example:

```bash
docker build --target build -t app:builder .
docker build --target test -t app:test .
docker build --target runtime -t app:production .
```

This illustrative syntax requires the Dockerfile to define the corresponding stages.

Useful patterns:

| Target | Purpose | Things to remember |
| --- | --- | --- |
| `build` | Inspect artifacts and compiler environment when a build fails | The target image may contain toolchains and dependencies unsuitable for deployment |
| `test` / `verify` | Run output validation steps in CI | A passing test build **does not automatically** output a runtime image unless runtime is also built |
| `runtime` | Create the final deployment image | Dependent stages must complete; unrelated stages can be skipped |
| Other intermediate stage | Analyze cache, contents, and file paths | Each selected target has its own configuration/layers |

With a Buildx builder using the `docker-container` driver, `--load` may be needed to load a single-platform target image into Docker Engine for `docker run`:

```bash
docker buildx build --target verify \
  --load -t multi-stage-lab:verify .
```

Note: `--load` has limitations when exporting multi-platform manifests, depending on the builder and image store. If the goal is publishing across multiple platforms, an appropriate registry output is usually used rather than assuming any multi-platform image loads locally in one command.

### Building a target vs. a stage that is only copied from

A named target that is **not on the dependency path of the final stage** may not be run by BuildKit when you only build runtime. If CI requires tests, you can split them:

```bash
docker build --target test -t app:test .
docker build --target runtime -t app:runtime .
```

Ensure the pipeline halts if building the test target fails. Another option is having runtime copy from a mandatory `verify` stage that already ran the checks, as in the lab. Choose the approach suited to avoiding unnecessary data in runtime.

## 7. Real-world example: Node.js frontend to Nginx

A frontend application has these steps:

1. Install Node.js dependencies.
2. Build JavaScript, CSS, and static assets.
3. Serve static files from Nginx.

Using a single Node.js image to both build and serve can leave npm cache, source code, and unnecessary toolchains inside the runtime. Multi-stage builds separate these cleanly.

Suppose the project has `package.json`, `package-lock.json`, source code, and an `npm run build` script producing `dist/`. Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

When building:

```bash
docker build -t frontend:multi-stage .
docker run --rm -p 127.0.0.1:8080:80 frontend:multi-stage
```

Then try accessing the page via browser or `curl http://127.0.0.1:8080/`.

In the runtime image:

- The base image is Nginx, not the Node.js build stage.
- Only the contents of `/app/dist/` are copied into Nginx's serving directory.
- `package.json`, `node_modules`, and source code are not brought over by `COPY --from=build /app/dist/`.
- Nginx's startup command uses the Nginx image's configuration, rather than inheriting `CMD`/`ENTRYPOINT` from the build stage.

**Note:** this example only fits when `dist/` contains static files and Nginx's default configuration is sufficient to serve the app. SPA routing, compression, caching headers, or runtime config may require additional Nginx configuration. If the project outputs files into `build/`, update the copy path accordingly.

### Avoid copying the entire `/app` directory

Do not accidentally write:

```dockerfile
COPY --from=build /app/ /usr/share/nginx/html/
```

This can bring along `node_modules`, source code, build config files, or unnecessary data. The result both bloats the image and risks exposing internal information. Copy only `/app/dist/` or the exact set of artifacts that actually need serving.

## 8. Go backend example: binary from builder to runtime

Go is commonly used to illustrate multi-stage builds because it can compile to a binary independent of the toolchain under appropriate conditions.

Suppose a project has `go.mod`, `go.sum`, and an application at `./cmd/app`. Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM alpine:3.21 AS runtime
RUN apk add --no-cache ca-certificates
COPY --from=build /out/app /usr/local/bin/app

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]
```

Meaning:

- Stage `build` has the compiler, module cache, and source code.
- `--platform=$BUILDPLATFORM` allows the compiler stage to run on the builder's architecture. `TARGETOS`/`TARGETARCH` control the target binary platform.
- `CGO_ENABLED=0` suits many pure-Go programs, though not every project supports running without CGO.
- Stage `runtime` receives only the binary and CA certificates for HTTPS, without carrying the Go toolchain.
- `USER 65532:65532` reduces privileges of the runtime process; the application still needs read/write permissions for the actual paths it uses.

To build the `linux/amd64` target with an appropriate builder:

```bash
docker buildx build --platform linux/amd64 \
  --load -t go-service:amd64 .
```

To build a multi-platform image using Buildx with a supporting builder:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/go-service:1.0 \
  --push .
```

The example registry must be replaced with a real address, appropriate push permissions, and testing on target platforms.

**You cannot assume `scratch` works by default for every application.** A `scratch` image lacks system libraries, a shell, CA certificates, or diagnostic tools. If a binary uses dynamic linking, reads timezone files, accesses CAs, or needs other runtime config, you must proactively supply those essential components. A lean runtime base is a good goal, but it must go hand in hand with running properly and troubleshooting.

## 9. Where else can you copy from besides a named stage?

`--from` does not only accept stage names or indices. It can also reference **external images** and **named build contexts** in supported configurations.

### 9.1. Copying from an external image

Example taking a reference configuration file from an Nginx image:

```dockerfile
FROM alpine:3.21 AS final
COPY --from=nginx:stable-alpine \
  /etc/nginx/nginx.conf /tmp/nginx-reference.conf
CMD ["cat", "/tmp/nginx-reference.conf"]
```

Here `nginx:stable-alpine` is an **image reference**. The builder may need to pull that image from a registry and access its filesystem to extract the file. It does not mean adding Nginx as the runtime base.

An appropriate scenario is extracting a set of files or a binary from a released, verified artifact image. Consider **pinning the image by digest** and evaluating provenance because tags can change.

### 9.2. Copying from a named build context

With Buildx/BuildKit, you can supply an additional named build context. Example:

```bash
docker buildx build \
  --build-context assets=./assets \
  --load -t app-with-assets:dev .
```

In the corresponding Dockerfile:

```dockerfile
FROM alpine:3.21
COPY --from=assets /logo.svg /app/logo.svg
CMD ["cat", "/app/logo.svg"]
```

This example requires the `./assets` directory to contain `logo.svg`. The name `assets` is supplied by the build command, rather than being a stage declared via `FROM ... AS assets`.

If a name collides between a stage and a context, the builder's name-resolution rules can cause confusion. Use clear names, avoid collisions, and document controlled artifact sources in CI.

### 9.3. Mistyping a stage name can trigger image pulls

Suppose you have `FROM alpine AS builder` but write:

```dockerfile
COPY --from=buider /out/app /app
```

The name `buider` is misspelled. The builder may try to interpret it as an **external image reference** and pull from a registry, leading to errors such as `pull access denied` or `failed to resolve source metadata`. When encountering an unexpected registry pull error on `COPY --from`, check the stage name before changing proxies or registry permissions.

## 10. Controlling artifact ownership and execution permissions

A binary may compile properly yet fail to run at runtime due to missing execute permission, unreadable files, or improper ownership.

Useful options:

```dockerfile
COPY --from=build --chown=10001:10001 \
  /out/app /usr/local/bin/app
```

or with a Dockerfile frontend supporting `--chmod`:

```dockerfile
COPY --from=build --chmod=0555 \
  /out/app /usr/local/bin/app
```

Points to keep in mind:

- `--chown` specifies the owner UID/GID of copied files, especially helpful when the runtime runs as a non-root user.
- `--chmod` sets the mode according to supported frontend syntax; consider whether the file should be executable, writable, or read-only.
- When copying a data directory, permissions on **individual files and subdirectories** also determine whether the application can read/write.
- User/group names only work when the target environment has matching account entries; using numeric UID/GID is clearer on minimal images.
- A `COPY --from` instruction does not automatically set the image's `USER`; you must use a separate `USER` instruction in the runtime stage.

Runtime example:

```dockerfile
FROM alpine:3.21
COPY --from=build --chown=10001:10001 \
  /out/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Even with ownership assigned, the program must remain compatible with libraries, syscalls, and the runtime environment. An `exec format error` typically relates to binary architecture; a `no such file or directory` error despite the file existing is sometimes caused by a missing interpreter or dynamic loader required by the binary in the target image.

## 11. BuildKit caching and output copy ordering

Multi-stage builds create a caching advantage because stable steps can be reused independently of frequently changing steps.

Example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN npm run build

FROM nginx:stable-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

When only files in `src/` are modified:

- `COPY package.json package-lock.json` and `RUN npm ci` can continue using the cache if relevant inputs stay unchanged.
- `COPY src/` changes, so the command building artifacts from source must be reconsidered for re-execution.
- `COPY --from=build` in runtime will receive the newly built artifact, not stale artifacts if sources changed and BuildKit detects the corresponding input change.

When `package-lock.json` changes, the dependencies section and downstream dependent steps may need to rebuild. Putting `COPY . .` before `RUN npm ci` often causes a minor source edit to needlessly invalidate the dependency install cache.

### Multi-stage does not automatically guarantee fast caching

Effectiveness also depends on:

- Instruction order and the set of files involved in each step.
- Whether `.dockerignore` excludes unrelated files.
- Whether base image/digest, `ARG`, `ENV`, and target platform changed.
- Whether the current builder instance holds the needed cache or is a fresh CI runner.
- How BuildKit cache mounts and external caches are managed.

Observe using:

```bash
docker build --progress=plain -t app:dev .
```

The output may print `CACHED` for reused steps. Do not confuse build cache with a container's writable layer or treat a cache hit as proof that artifacts have been tested/secured.

## 12. Security: copy only verified artifacts

A major reason to split stages is to reduce unnecessary components entering the final image. However, **`COPY --from` does not automatically filter out secrets or vulnerabilities**. If the copy source contains sensitive files, they can still end up in the runtime image.

### 12.1. Avoid copying the entire filesystem

Do not do this:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=build / /
```

This command can carry build tools, source code, caches, config files, and intermediate data from builder to runtime, defeating the goal of shrinking the image and enlarging the attack surface. Copy **only the exact artifacts needed to run**.

### 12.2. Do not put secrets into build layers

Risky example:

```dockerfile
# DO NOT USE IN PRODUCTION
ARG API_TOKEN
RUN echo "$API_TOKEN" > /out/token.txt
```

Even if the runtime stage does not copy `/out/token.txt`, the secret can still appear in cache, history, build logs, or build provenance. Do not treat "the final image lacks the file" as a sufficient protection mechanism.

When a build needs credentials, use BuildKit secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token \
    && echo "Secret provided for this build step"
```

Secret mounts do not automatically create a filesystem layer containing the secret. Still, scripts inside a `RUN` step can intentionally or accidentally print or copy the secret; you must control build logic, CI permissions, and cache access.

### 12.3. Verify outputs, not just build success

A solid pipeline should:

1. Build artifacts with explicitly versioned dependencies and sources.
2. Run tests/lint/scanning commensurate with risk level.
3. Transfer only verified artifacts into the runtime stage.
4. Inspect the final image: components, user permissions, entrypoint, CAs, libraries, and runnability.
5. Identify images by digest, manage provenance/SBOM where required, and deploy through a controlled registry.

A stage named `verify` provides no quality assurance if it does not actually execute checks or is not included in the CI flow.

## 13. Common mistakes with `COPY --from`

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `COPY --from=build` reports missing source file | Output at different path or stage did not create artifact | Check `RUN` creating the file, `WORKDIR`, and use absolute paths |
| `COPY --from=builder` tries to access a registry | Stage name misspelled, interpreted as an external image | Check `FROM ... AS ...` and `--from` |
| Runtime fails with `no such file or directory` despite file existing | Missing dynamic loader/interpreter, libraries, or wrong shebang path | Inspect binary/linking and base image/runtime dependencies |
| Runtime reports `permission denied` | Artifact lacks execute permission or UID/GID lacks access | Check file mode, `--chmod`, `--chown`, and `USER` |
| Runtime image is still very large | Copied entire source/dependencies or used build stage as runtime base | Copy exact artifacts, select suitable runtime base |
| `ENV`/`CMD` from builder missing in runtime | `COPY --from` copies only selected filesystem entries, not image config | Redeclare config in the runtime stage |
| `--target runtime` does not run test stage | Test stage not on runtime dependency path and CI does not build test target | Attach verify stage as dependency or invoke test target separately in CI |
| Built on AMD64 fails on ARM64 | Binary compiled for wrong target arch, runtime image/platform mismatch | Check Buildx platform, cross-compilation, and test on target |
| Build cache not reused | Different builder, changed inputs, changed stage dependencies, or changed context | Check `--progress=plain`, cache source, and input files |
| Static files do not appear | Wrong `dist`/`build` path or wrong copy destination | Check artifact path and server configuration |

### Quick debugging workflow

When `COPY --from=build /out/app ...` fails:

```bash
# Build only the source stage to inspect artifacts.
docker build --target build -t debug-build-stage .

# If the stage has a shell and necessary tools:
docker run --rm --entrypoint sh debug-build-stage \
  -c 'ls -la /out'
```

The illustrative command requires a `build` stage and a target image containing `sh`; for `scratch` or distroless images, this approach does not apply. With the `docker-container` driver, `--load` may be needed when building a target for `docker run`.

Then inspect the final Dockerfile:

```bash
docker build --progress=plain -t app:runtime .
docker image inspect app:runtime
```

If the build succeeds yet runtime still fails, check file paths, permissions, architecture, libraries, and `ENTRYPOINT`/`CMD` configuration. Do not randomly modify registry credentials before ruling out a stage name typo.

## 14. Questions and exercises

**Exercise 1 – Stage names vs. indices.** Why is `COPY --from=builder` usually easier to maintain than `COPY --from=0`? What can happen when adding a new stage at the top of a Dockerfile that uses indices?

**Exercise 2 – Source path.** Stage `build` has `WORKDIR /src` and `RUN echo done > artifact.txt`. The runtime stage writes `COPY --from=build /artifact.txt /app/artifact.txt` and fails. What is the correct source path and why?

**Exercise 3 – Copying metadata.** The build stage has `ENV APP_MODE=release` and `CMD ["node","server.js"]`. Runtime has `FROM alpine` and `COPY --from=build /out/app /app`. Does runtime automatically inherit the old ENV/CMD? What must be declared?

**Exercise 4 – Did tests actually run?** There are three stages: `build`, `test`, and `runtime`. Runtime only copies from `build`. CI runs only `docker build --target runtime`. Can you state that the test stage ran? Name two ways to make testing a condition for release.

**Exercise 5 – Frontend.** A Node.js build stage generates `/app/dist`. The final image uses Nginx. Write an appropriate `COPY --from` instruction and explain why you should not copy all of `/app`.

**Exercise 6 – Runtime binary.** The final image has `/usr/local/bin/app`, yet the container reports `no such file or directory`. Name two causes besides the file literally not existing and the next inspection step.

**Exercise 7 – Security.** Multi-stage builds can make the runtime image smaller, but do they completely eliminate the risk of secrets leaking through build cache/logs/provenance? How should you handle secrets at build time?

### Suggested answers

1. Stage names do not depend on position, making them more stable when reordering `FROM` instructions; indices can point to the wrong stage.
2. `/src/artifact.txt`, because `WORKDIR` affects where `RUN` creates files, while `COPY --from` resolves paths from the root filesystem of the source stage.
3. No. You must configure `ENV`/`CMD`/`ENTRYPOINT` and any required metadata in the runtime stage.
4. No. CI can build the `test` target first and only release when it passes, or runtime can copy outputs from a `verify` stage positioned on a mandatory dependency path.
5. `COPY --from=build /app/dist/ /usr/share/nginx/html/`. Copying all of `/app` can bring source code, dependencies, and sensitive files along.
6. Missing dynamic loader/interpreter or binary for the wrong architecture; inspect file type, linking, base image, and target platform.
7. No. Use BuildKit secret mounts, restrict CI permissions, never write/print secrets into layers, and copy only necessary artifacts into the final image.

## Key takeaways

- **`FROM ... AS name`** names a stage to convey intent and make Dockerfiles easier to refactor.
- **`COPY --from=name /source /dest`** copies files/directories from the source stage's filesystem; the source path starts from the source stage's root, not its `WORKDIR`.
- **`COPY --from` does not automatically copy image metadata** such as `ENV`, `CMD`, `ENTRYPOINT`, or the full build toolchain. The runtime stage must declare and install what it truly needs.
- **`--target`** lets you build a specific stage for inspection; independent test stages do not automatically run when building only the final image.
- Multi-stage builds only pay off when you **copy the exact artifacts**, manage permissions, runtime dependencies, caches, and provenance, and maintain a process to test the result.

Naming stages and copying outputs purposefully helps a Dockerfile cleanly separate build/test/runtime, reduce redundant components, and create easier-to-deploy images. Combined with BuildKit, Buildx, and Compose, it is a critical technique for optimizing builds, controlling the supply chain, and troubleshooting deployment issues with evidence.
