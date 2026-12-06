# Shrinking Image Size While Preserving Runtime Dependencies

A Docker image packed with compilers, package managers, source code, tests, caches, and build logs may **work**, yet it is bloated, slow to pull, and ships unnecessary software into production. Conversely, if you try to make an image "as small as possible" by stripping libraries, certificates, or system data that the application relies on, the container may fail at startup or crash only under specific runtime conditions.

The goal of build optimization is not deleting as many files as possible, but producing a **lean runtime image that retains every dependency truly needed at runtime** and can be verified through build, test, and deployment workflows. This is an essential capability in the Docker module when working with Dockerfiles, BuildKit, caching, Docker Engine, Compose, resource limits, and supply-chain security.

> **Scope:** Exercises run on Docker Engine / Docker Desktop with Linux containers. The Go example uses `golang:1.26-alpine` to build and `scratch` as the final stage; Node.js and Python examples serve as reference patterns to adapt to actual dependencies. Commands operate only on images and containers created for this lab.

## 1. Understanding Image Size and Runtime Dependencies Accurately

A Docker image consists of **filesystem layers** and configuration metadata. Images sharing base layers can share storage blocks; when pulling an image from a registry, layers are downloaded and unpacked according to the manifest. Several size concepts are easily confused:

| Concept | What does it reflect? | What NOT to mistake it for |
| --- | --- | --- |
| Local image size in `docker image ls` | Image size metric as reported by Docker | Exact bytes transferred over the network across every registry |
| `.Size` in `docker image inspect` | Total image size metric via Docker API | Actual RAM consumed by the running application |
| `docker image history` | Historical steps/layers and recorded sizes | A complete inventory of every file or proof that an image is secure |
| BuildKit cache size | Intermediate data used for **faster builds** | Size included in full inside the final image |
| Compressed manifest/layer size on registry | Data transferred during pull per platform, affected by compression/dedup | Always matching unpacked local image size |
| Writable layer / container data | Data generated while the container runs | Content baked into the image by default |

**Build-time dependencies** are items needed only to produce artifacts, such as compilers, C/C++ headers, TypeScript compilers, test frameworks, package caches, or source code unnecessary for operations.

**Runtime dependencies** are components required while the process executes, for example:

- Compiled binaries or application code, the appropriate runtime/interpreter, and production dependencies.
- OS dynamic libraries (`libc`, `libstdc++`, OpenSSL, etc.), native modules, and dynamic loaders if dynamically linked.
- CA certificates for HTTPS/TLS verification; timezone or locale data if used by code.
- Sample/template files, migrations, fonts, static assets, **non-sensitive** default configs, or required system data.
- File permissions, writable directories, and appropriate UID/GID when running non-root.

The set of everything the program **genuinely needs to run all supported functional paths** is practically referred to as the *runtime dependency closure*. Optimization means transferring **exactly that set** into the final image without carrying the entire build environment along.

```mermaid
flowchart TD
    A["Build context + Dockerfile"] --> B["Build stage: compiler, dev deps, toolchain, cache"]
    B --> C["Runnable artifact"]
    B --> D["Dev deps, source/tests, cache, build tools"]
    C --> E["Final/runtime stage"]
    R["CA certs, runtime libs, assets, user/permissions"] --> E
    D -. "Excluded from final image" .-> X["Omitted from release image"]
    E --> F["Test startup, TLS, DB, files, locale, graceful shutdown"]
    F -->|"Pass"| G["Release image"]
    F -->|"Missing dependency"| R
```

## 2. Principles That Actually Reduce Image Size Effectively

| Technique | Primary benefit | Risk if applied mechanically |
| --- | --- | --- |
| **Multi-stage build** | Copies only artifacts and runtime dependencies from builder to final image | Omitting dynamic libraries, assets, certificates, or migrations |
| Choosing an appropriate base (`slim`, Alpine, distroless, `scratch`) | Cuts unnecessary packages and attack surface | `glibc`/`musl` mismatch, missing shell/certs/locale |
| Installing **only** required runtime packages | Cuts size and number of packages needing patches | Mistakenly dropping native libs, fonts, timezones, or TLS CAs |
| `.dockerignore` | Shrinks build context, avoids copying unrelated files | Accidentally ignoring files needed at runtime |
| Combining install and cache cleanup **in the same RUN** | Prevents keeping unneeded caches in a layer | Accidentally deleting runtime software |
| Separating production and development dependencies | Keeps build/test tools out of runtime | Misclassifying a runtime module as a dev dependency |
| BuildKit cache mounts | Speeds up rebuilds without putting package caches into the image | Confusing build speed with image size |
| Multi-stage + selective `COPY --from` | Precisely controls which files reach the final stage | Missing data files, symlinks, or file ownership |

An optimization **counts as successful only if** (1) the result runs correctly, (2) size or related cost measurably decreases, and (3) maintenance/security risk does not rise past acceptable bounds.

### Why Deleting Files in a Later Layer Is Not Enough

Docker images record filesystem changes layer by layer. **Poor example:**

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
```

In this form, caches created during the first `RUN` instruction can still consume bytes in the lower layer, even though they are "hidden/deleted" in the later layer. Better approach:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Note that `ca-certificates` here is only an example of a **genuinely needed runtime package** for workloads making TLS connections. Not every application needs the same package list. If `curl` is not needed at runtime, rather than installing and removing it, **never install it in the final image**.

An even better technique when builds require heavy compilers and dependencies is **not introducing them into the final stage at all**, via multi-stage builds.

## 3. Multi-Stage Builds: Separating Build and Runtime Environments

Each `FROM` instruction begins a **stage**. An initial stage can use a large image packed with SDKs and toolchains; the final stage uses a smaller base and receives only files selected via `COPY --from=<stage>`.

```mermaid
flowchart LR
    S["Build stage<br/>Go SDK + source + compiler"] -->|"COPY --from=build /out/server"| F["Runtime stage<br/>binary + CA certs"]
    S -->|"Not copied"| O["Compiler, source, cache, build tools<br/>absent from final image"]
    F --> D["docker run / deployment"]
```

**Principle:** The final image should contain only **built artifacts** and all necessary runtime dependencies; never copy `/usr/local/go`, package caches, or test outputs from the builder into the final stage.

### 3.1. Runnable Lab: Minimal Go HTTP Server

In a **fresh, empty directory** on a machine with Docker CLI, create `main.go`:

```go
package main

import (
    "fmt"
    "log"
    "net/http"
)

func main() {
    http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.WriteHeader(http.StatusOK)
        fmt.Fprintln(w, "ok")
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", nil))
}
```

Because this demo uses only the **Go standard library**, the build command can compile `main.go` directly without a `go.mod`. Real-world applications typically use Go modules with managed and pinned `go.mod`/`go.sum`.

Create `Dockerfile.naive` to see how a **single stage** retains the SDK:

```dockerfile
FROM golang:1.26-alpine
WORKDIR /src
COPY main.go .
RUN go build -o /server ./main.go
EXPOSE 8080
CMD ["/server"]
```

Build this image:

```bash
docker build -f Dockerfile.naive -t build-lab:naive .
```

The `build-lab:naive` image contains the Go SDK, toolchain, and extensive **build-time** assets, even though the running container only needs `/server` and its runtime dependencies.

### 3.2. Optimized Dockerfile Using Builder and scratch

Create `Dockerfile` in the same directory:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src

# Ensure a CA bundle is available to copy for HTTPS applications when needed
RUN apk add --no-cache ca-certificates

COPY main.go .
ARG TARGETOS
ARG TARGETARCH

# Demo uses standard library; disable CGO to produce a static Linux binary
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./main.go

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt

# Numeric UID/GID; scratch has no /etc/passwd
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Key points explained:

- `FROM --platform=$BUILDPLATFORM` picks the builder image matching the build host architecture; `TARGETOS`/`TARGETARCH` are build arguments supplied by BuildKit for the target platform. This combination helps in multi-architecture builds.
- `CGO_ENABLED=0` suits pure-Go applications and generally yields a Linux binary **with no dependency on libc's dynamic loader**. If a project uses C/C++/CGO or native libraries, you cannot simply disable CGO without altering behavior.
- `-trimpath` strips build paths from parts of Go binary metadata; `-ldflags="-s -w"` trims symbol/debug tables from the binary. In return, debugging/symbolication can be harder; consider retaining debug symbols as a separate artifact for production.
- `FROM scratch` creates a minimal final stage **with no shell, libc, package manager, or default filesystem files**. It receives only explicitly copied files and declared metadata.
- The CA bundle is copied because applications **may** need TLS verification when calling HTTPS services. Although the demo endpoint only serves `/health`, this illustrates a dependency easily forgotten during image slimming.
- `USER 65532:65532` runs the process under a non-root UID/GID. The current app only listens on port 8080 and does not write to the root filesystem, so it requires no writable directories.
- `EXPOSE 8080` documents the application port; it **does not publish the port to the host**. You must pass `-p` at runtime to call it from the host.

Build and test:

```bash
docker build -t build-lab:multi .

docker run -d --name build-lab-http \
  -p 127.0.0.1:18080:8080 \
  build-lab:multi

curl --fail http://127.0.0.1:18080/health
docker logs build-lab-http
docker rm -f build-lab-http
```

Expected `curl` output is `ok` with HTTP status 200. If host port `18080` is occupied, pick another free port. Under Docker Desktop, port forwarding runs through Docker Desktop's management layer.

> **Do not miss this:** `scratch` is suitable only once you have **verified** no dynamic loader is needed and all required runtime files have been copied. A minimal Go example does not mean every Go app—or apps in other languages—can run on `scratch`.

## 4. Keeping Complete Runtime Dependencies: Checklist by Workload

| Workload | Items typically needed only at build time | Components potentially needed at runtime |
| --- | --- | --- |
| Pure Go, CGO disabled | Go SDK, `go build`, source, module cache | Binary, CA certificates for HTTPS calls, timezone data if using IANA timezones |
| Go with CGO enabled | C compiler, headers, linker, SDK | Binary **plus compatible dynamic libraries/loader**, likely including `libc` |
| Node.js / TypeScript | TypeScript compiler, bundler, `devDependencies`, TS source | Node runtime, production `node_modules`, native addon libs, `dist` files, assets |
| Python | C compiler, build toolchain, package/wheel build cache, test deps | Python interpreter, runtime packages, extension modules, and matching system shared libs |
| Java | JDK, Maven/Gradle, source/tests | Suitable JVM or custom runtime, JAR, keystore/cacerts, locale/timezone/agents as needed |
| PDF/image generators | Build tools and source | Fonts, `fontconfig`, rendering/image libraries if actually used by the program |
| TLS-communicating APIs | Dependency download tools at build time | CA trust store and appropriate crypto/TLS libraries |

**Never blindly copy all of `/usr/lib` from the builder**: doing so bloats image size and obscures what the final image actually needs. Inspect dynamic dependencies (using `ldd`, `readelf`, or suitable tools inside a **builder/debug stage**) and add only runtime packages with a clear justification.

### 4.1. Alpine, slim, distroless, and scratch Are Not Freely Interchangeable

- **Alpine** is small and uses **musl libc**. Binaries or native modules compiled against **glibc** on Debian/Ubuntu may fail to run on Alpine even if all application files are copied.
- **Debian/Ubuntu slim** uses glibc, fitting many common runtimes and native modules; larger than ultra-minimal bases yet often saves integration and troubleshooting effort.
- **Distroless** contains only a minimal runtime environment per image flavor. Usually lacks a shell or package manager; select the right runtime variant, architecture, user, and libraries.
- **`scratch`** is completely empty; suited for static binaries and intentionally copied system data. Contains no `/bin/sh`, so do not expect `docker exec CONTAINER sh` to work.

"Smaller image" **does not necessarily mean** "better runtime." For workloads with native libraries or operational debugging requirements, a `slim` image may be more cost-effective overall than `scratch`/distroless.

### 4.2. Easily Forgotten Dependencies in Minimal Runtimes

**CA certificates:** apps making outbound HTTPS calls usually need a CA trust store. Without a CA bundle, failures may surface only when calling a partner API: "certificate signed by unknown authority." Exact certificate lookup details depend on the Go/Python/Node runtime and environment.

**Timezone / locale:** some libraries require IANA zone data and locales; a UTC-only environment may suffice for simple services but fail for timezone-aware scheduling. Go can embed `time/tzdata` or copy timezone data depending on application design.

**Dynamic libraries:** `no such file or directory` when running an **existing** binary is sometimes caused by a missing **dynamic loader** or shared library rather than a wrong binary path.

**Assets:** template files, static assets, SQL migrations, schemas, fonts, or certificates do not automatically accompany a compiled binary or `dist` folder. If the runtime reads those files, copy them and test those code paths.

**Write permissions:** non-root runtimes typically cannot write to `/`, `/app`, or root-owned directories. Place writable directories on volumes or create directories with appropriate ownership/permissions rather than reverting to root to dodge errors.

## 5. Node.js Pattern: Build with devDependencies, Run with Production Dependencies

With TypeScript or bundlers, the dependency set for building **differs** from the set for running. You can use two or three stages—for example, a project with `package-lock.json`, a `build` script producing `dist/server.js`, and runtime packages properly declared in `dependencies`:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:24-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build --chown=node:node /app/package.json ./package.json
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

This is a **pattern to adapt to your project**, not a standalone runnable example without source code, package scripts, and a lockfile.

- The build stage needs `devDependencies` to run the TypeScript compiler/bundler; `npm prune --omit=dev` strips dev-only packages from `node_modules` before copying to runtime.
- The runtime stage still requires **Node.js**; you cannot switch to `scratch` merely because `dist/server.js` was emitted, unless you truly produce a standalone Node-free artifact.
- If the app reads templates, `public/`, migrations, or configuration files at runtime, add `COPY --from=build` for those paths too.
- If the project uses native addons, builder and runtime must have **compatible ABI, architecture, and system libraries**. Using the same base family (`bookworm-slim`) across both stages eliminates one class of mismatch, though it does not guarantee every native dependency is installed.
- Placing a production module inside `devDependencies` is a package-manifest bug, **not a reason to copy all `devDependencies`** into the final image.

A cleaner variant uses a dedicated `deps` stage running `npm ci --omit=dev` and copies production `node_modules` from there into runtime. That can be easier to audit than `npm prune`, while still requiring matching architecture, runtime, and lockfile.

## 6. Python and Native Dependencies: Do Not Copy a Virtualenv Blindly

A common technique is building Python wheels in a builder, then installing **only** the wheels and needed runtime libraries into a Python slim runtime:

```dockerfile
# syntax=docker/dockerfile:1
# Outline example for a project with requirements.txt
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src"]
```

This assumes wheels can be built in the chosen build environment and `src` is a Python package with a matching entrypoint. If `requirements.txt` contains packages needing C headers/compilers, the builder may need extra build dependencies; if a wheel contains `.so` extensions linked against system libraries, the runtime still needs **those runtime shared libraries**. Caches and wheel artifacts stay in the `wheels` stage; BuildKit uses a **bind mount from that stage only during installation**, so the wheel store itself does not become a layer in the final image. `pip install --no-cache-dir` only limits pip's cache and does not strip needed binary dependencies or code.

**Avoid this common mistake:** copying a `venv` verbatim from Debian to Alpine, switching Python versions across stages, or copying an incompatible interpreter. Paths, architectures, ABIs, and native libs can break imports. Multi-stage patterns must be tested using the actual final image in the target environment.

## 7. Optimizing Build Context, Cache, and Data Layers

### 7.1. Shrinking Inputs with .dockerignore

Create `.dockerignore` in the build context to avoid sending unrelated files:

```dockerignore
.git
**/*.log
node_modules
.venv
__pycache__
coverage
dist
build
.env
.env.*
tmp
```

Adjust patterns to fit the project; if an app **requires** a pre-existing `dist` folder from the build context, do not ignore it. If runtime needs assets in `build`, ensure they are built inside a stage or copied properly.

`.dockerignore` shrinks the context sent to the builder and lowers the chance of accidentally copying internal files into the image. Yet **it does not guarantee a small final image**: only `COPY`/`ADD` steps and build outputs create new layer data.

### 7.2. Ordering the Dockerfile for Cache Reuse

In a Node.js project, copy manifests/lockfiles, install dependencies, then copy source:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Source changes unrelated to dependencies stand a good chance of reusing `npm ci`. Caching **cuts build time**; it does not mean every cache resides in the final image. In multi-stage builds, builder caches and toolchains may stay in BuildKit's cache store while **staying out of the runtime image filesystem**.

### 7.3. BuildKit Cache Mounts

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
```

Cache mounts speed up package downloads across builds on the same builder, yet cache mount contents **are not automatically copied into the image**. On a fresh CI builder, the cache may be empty; build correctness must never depend on pre-populated cache contents.

For Go, mount caches at `/go/pkg/mod` and `/root/.cache/go-build` for module projects. For `apt`, caches may need `sharing=locked` to avoid collisions during concurrent builds.

### 7.4. Never Add and Delete Large Files Across Separate Layers

**Counterproductive optimization attempt:**

```dockerfile
COPY large-test-fixtures/ /fixtures/
RUN npm run build
RUN rm -rf /fixtures
```

Fixture contents can persist inside the `COPY` layer even though they vanish from the final filesystem view. If fixtures are needed only for testing/building, use multi-stage builds and copy only output artifacts to runtime, or use a BuildKit bind mount for temporary inputs when suitable.

**Note:** Merging every command into one giant `RUN` is not an end in itself. Favor layer boundaries that cache cleanly and audit easily, while keeping redundant data out of the final image.

## 8. Measuring Before and After Optimization

Never claim an optimization saved a given number of megabytes without measuring. For the two Go lab images:

```bash
docker image ls build-lab

docker image inspect --format 'name=build-lab:naive size={{.Size}} bytes' build-lab:naive
docker image inspect --format 'name=build-lab:multi size={{.Size}} bytes' build-lab:multi

docker image history --no-trunc build-lab:naive
docker image history --no-trunc build-lab:multi
```

Observe **measured differences** rather than assuming `scratch` weighs 0 bytes: the final image still holds the binary and CA bundle. Exact byte counts vary by base version, CPU architecture, toolchain, compiler flags, and source.

| Metric | How to measure | Question answered |
| --- | --- | --- |
| Local image size | `docker image ls` or `image inspect .Size` | Did the final image get smaller? |
| Layers / history | `docker image history` | Which steps may be adding substantial data? |
| Build cache | `docker buildx du` (with a compatible Buildx builder) | How much space goes to build cache, **distinct from the final image**? |
| Build duration | Timing from CI/build logs in the same environment | Did the optimization slow builds down excessively? |
| Pull duration | Measure pull time on a comparable network/registry | Did transfer and startup actually improve in practice? |
| Runtime outcome | HTTP tests, logs, healthchecks, integration tests | Does the new image still run properly? |

Compressed registry sizes can differ considerably from local metrics. For multi-platform images, measure **the exact deployed platform** and inspect manifest/layer structures when comparing pull costs.

## 9. Testing Runtime Dependencies Before Release

An image small enough to print `--help` is not ready for release. Test the actual **final image** with production-like environment variables and resource limits.

| Test category | Recommended scenarios | Failures caught |
| --- | --- | --- |
| Startup | Run CMD/ENTRYPOINT, inspect exit code and logs | Missing interpreter/loader, wrong file paths, permission denied |
| Endpoints | Call primary HTTP/health/CLI commands | Wrong port, broken binary, missing config |
| HTTPS/TLS | Call a valid test TLS endpoint | Missing CA certificates or TLS libraries |
| Database / native libs | Execute queries or C-extension paths | Missing `libpq`, `libstdc++`, ABI mismatches |
| Assets/templates | Render pages, PDFs, templates, migrations | Missing fonts, static files, schemas |
| Timezone/locale | Process timestamps in required timezones | Missing IANA timezone data/locale |
| Non-root / read-only | Run with non-root UID and read-only rootfs if required | Missing writable directory, invalid file permissions |
| Shutdown | Send SIGTERM/stop, verify cleanup | PID 1 ignoring signals, data loss |
| CPU/memory | Apply appropriate resource limits | OOM or misconfiguration |

With `scratch` or distroless images lacking a shell, `docker exec CONTAINER sh` does not work. **Never add a shell to a production image just for debugging**: rely on logs, HTTP probes, metrics, host tooling, or a dedicated debug stage built from the builder to inspect filesystems and binaries.

### A Decision Workflow

```mermaid
flowchart TD
    A["Propose dropping package / changing base"] --> B["Know when the package or file is used?"]
    B -->|No| C["Read app docs, inspect dependencies, and measure"]
    C --> B
    B -->|Yes| D["Build final image and measure .Size"]
    D --> E["Test all critical runtime code paths"]
    E -->|"Missing dependency"| F["Add only the needed runtime component"]
    F --> D
    E -->|"Pass"| G["Assess security, operations, and cost"]
    G --> H["Record results and release"]
```

## 10. Supply-Chain Security and Maintainability

Trimming unnecessary packages reduces items to track/patch and can shrink the attack surface. However, **small size alone does not prove an image is secure**; a 10 MB binary can still contain vulnerabilities, while a larger image may require valid runtime packages.

- Choose bases from trusted sources and update on a schedule; consider **digest pinning** for traceable builds. Mutable tags (even narrow version tags) can shift over time.
- Lock dependency versions via lockfiles/module checksums and verify artifact provenance in CI; generate SBOMs and scan for CVEs per organizational policy.
- Never put secrets into `ARG`, `ENV`, or `COPY` and delete them later. Use **BuildKit secret mounts** and proper runtime secret management. Secrets in layers or build logs remain exposed.
- Copy artifacts selectively and use `COPY --chown` / `USER` when needed; never abuse root privileges to mask permission bugs.
- Keep debug/test tools out of release images using dedicated stages and `docker build --target` if needed. Run CI tests against the final image, not just the builder.
- Maintain a clear rollback path. Switching a base image from `glibc` to `musl` or from full to `scratch` must be treated as a runtime change requiring full testing, not just a size optimization.

## 11. Common Failures When Over-Optimizing

| Symptom | Likely causes to check | How to handle |
| --- | --- | --- |
| `exec /server: no such file or directory` despite file existing | Missing dynamic loader, wrong CPU architecture, or wrong ELF interpreter | Inspect with `file`/`readelf`/`ldd` in a builder/debug stage; pick matching runtime base |
| `error while loading shared libraries` | Missing dynamic library | Install required runtime libraries or build statically if feasible |
| Node `Cannot find module ...` | `npm prune --omit=dev` removed a runtime dependency | Declare package under `dependencies`; check entrypoint and runtime imports |
| Python `ImportError` / `libXYZ.so not found` | Wheel/native extension needs a system library or matching Python ABI | Align libraries and interpreter versions across stages |
| HTTPS reports `certificate signed by unknown authority` | Missing CA bundle, misconfigured CA trust/SSL | Copy/install valid CA certificates; inspect TLS chain and CA policy |
| Date/time calculations fail only for local timezones | Missing timezone database/locale | Add required zoneinfo/locale data or use runtime timezone support |
| Cannot render PDFs or fonts look wrong | Missing fonts or renderer configs | Include required fonts and rendering runtime libraries |
| `permission denied` under non-root `USER` | Root-owned files, unwritable directory, volume permission mismatch | Check UID/GID and paths; set ownership at build time and align volume permissions |
| `docker exec ... sh` fails | Runtime uses `scratch`/distroless without a shell | Use logs, probes, or a separate debug stage instead of adding a shell to prod |
| Local image is small yet pull stays slow | Layer/registry structure, compression, network speed, or target arch | Measure actual compressed size and pull path; check caching/dedup |
| Image does not shrink after deleting cache in a later `RUN` | Files remain in an earlier layer | Clean up in the **same `RUN`** or use multi-stage to exclude from final image |

## 12. Synthesis Practice and Self-Assessment Questions

### Hands-On Exercise

1. Create `main.go`, `Dockerfile.naive`, and `Dockerfile` as shown in section 3. Build `build-lab:naive` and `build-lab:multi`.
2. Use `docker image inspect` for `.Size` and `docker image history` to compare; record actual byte counts instead of estimates.
3. Run the multi-stage image, request `http://127.0.0.1:18080/health`, inspect logs, and verify `ok` is returned.
4. Try building a final `scratch` variant **without copying the CA bundle**. Predict whether the demo app will still serve `/health`; explain why passing that check **does not prove** outbound HTTPS still works.
5. In a controlled environment, add an HTTPS/TLS or timezone-calculation test. Compare failures before and after adding the required runtime data.
6. Inspect a real Dockerfile from a learning project; mark dependencies as **build-only** vs. **runtime-needed**. Propose stage separation, `.dockerignore`, and tests confirming no dependency was omitted.

### Reasoning Questions

1. Why is looking at line counts in `docker image history` insufficient to know which packages an image contains and which are genuinely needed at runtime?
2. Why might deleting `/var/lib/apt/lists` in a **subsequent `RUN`** fail to shrink the earlier layer?
3. With Go and CGO enabled, should you always use `scratch`? What details must be checked?
4. Why might a Node.js app still need `node_modules` at runtime after `npm run build`? In what scenarios can it run with fewer or no runtime modules?
5. Does a large `docker buildx du` result mean the final image is huge? Explain the difference between build cache and runtime image.
6. How can `.dockerignore` speed up builds and lower secret-exposure risk, and why must it not be treated as the sole secret-protection measure?
7. Can a smaller image that breaks HTTPS calls and PDF generation be considered "optimized"? Why?
8. When switching a runtime base from `debian:slim` to Alpine, what kinds of incompatibilities can happen with native modules?

### Cleaning Up Lab Resources

Once finished, remove only the images and containers **created specifically for this lesson**:

```bash
docker rm -f build-lab-http
docker image rm build-lab:naive build-lab:multi
```

If the container was already removed in section 3, `docker rm -f` may report that the container does not exist; simply remove whichever lab artifacts still exist. Never run `docker system prune` or delete other volumes on a shared host to clean up an exercise.

## References

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `FROM` stages and `COPY --from` to retain only needed artifacts.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): base selection, trimming redundant packages, version pinning, and image maintenance.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): layer ordering, `.dockerignore`, BuildKit cache mounts, and external build cache.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY`, `ARG`, `USER`, multi-stage builds, and `--mount`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): supplying secrets during builds without embedding them directly into images.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): inspecting step/layer history of an image.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): reading image metadata and size.
- [Docker Docs — Image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/): layer mechanics and how they affect image size.
