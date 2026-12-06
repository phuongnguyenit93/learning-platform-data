# Optimizing File Count, Dependencies, and Output Image Size

> **Chapter:** Image Build, Cache Optimization, and Multi-Stage Build Organization

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images while managing networking, storage, resources, security, and the deployment lifecycle. A well-organized image contains only what the application needs to run, with a reasonable file count, an appropriate dependency set, and a size suited for distribution.

Image optimization is not just picking a small base image. Builders must understand which files enter the build context, which components get stored in layers, which libraries are needed at runtime, and which components serve only compilation or testing. Reducing unnecessary data generally makes images build faster, pull and unpack faster, consume less storage, shrink the attack surface, and become easier to inventory.

## 1. How Do Image Size and File Count Matter?

Docker images are structured as layers. Each layer holds filesystem changes produced during the build. When a container is created, layers are combined into the filesystem used by the process; the container gets a dedicated writable layer when running.

An image can grow large for many reasons:

- The base image includes a broader OS and library set than the application requires.
- The runtime image retains compilers, build tools, package managers, or headers needed only during compilation.
- The build context brings in source code, tests, docs, caches, logs, and unneeded directories.
- Dependencies install full development, test, and runtime packages together.
- Package managers keep indexes, downloaded archives, or caches after installing.
- Temporary files are created and deleted in a separate layer, leaving old bytes in the earlier layer.
- Build artifacts, intermediate binaries, and multiple library versions coexist in the final image.

File count matters too. Thousands or tens of thousands of small files can increase layer creation, unpacking, filesystem metadata management, inventorying, and vulnerability scanning overhead. However, there is no single universal file-count threshold for every workload. Evaluate file count alongside data size, directory layout, filesystem type, runtime, and deployment model.

Distinguish these metrics:

| Metric | Meaning |
|---|---|
| Build context size | Data sent to the builder to execute the build |
| Image size | Size of the image layers as reported by the tooling |
| Compressed transfer size | Compressed data transferred to or from a registry |
| Container writable layer | Data generated while the container runs and writes to its writable layer |
| Build cache | Intermediate results retained by the builder for reuse |

These metrics are not equal. A large build context does not necessarily produce a large image if the Dockerfile copies only a small subset. Image size shown in the CLI usually reflects layer sizes as calculated by the engine, while registry transfers are compressed and can reuse existing layers. Container writable layer size is also distinct from image size.

## 2. Measure Before Optimizing

Optimization should start with measurements. Changing a base image without measuring may shave off some space while missing the primary cause.

### 2.1. Inspecting Image Size

List images:

```bash
docker image ls
```

Inspect layer sizes in build history:

```bash
docker image history my-service:1.0
docker image history --no-trunc my-service:1.0
```

`docker image history` helps identify which build step produced large layers. The `SIZE` column points to package install steps, artifact copies, or large data additions. History output does not always reveal every file inside a layer; combine it with filesystem inspection and the Dockerfile.

View image metadata:

```bash
docker image inspect --format 'Size={{.Size}} bytes' my-service:1.0
docker image inspect --format '{{json .RootFS.Layers}}' my-service:1.0
```

Layers can be shared across multiple images. Therefore, do not simply sum the displayed sizes of every image to infer actual disk usage. Registries also transfer layers compressed, so download size differs from unpacked filesystem size.

### 2.2. Measuring Build Context and Counting Files

Before building, check total size and file count in the project directory on Linux:

```bash
du -sh .
find . -type f | wc -l
```

List the largest directories:

```bash
du -h -d 2 . | sort -h
```

These commands measure the working directory and do not reflect the exact content the builder receives after `.dockerignore` is applied. Check ignore rules and build logs to understand the effective context.

If an image analysis tool like `dive` is available, use it to inspect files per layer, spot data deleted in a later layer that remains in an earlier layer, and locate unneeded files in the final image. Such tools support analysis; removal decisions still depend on runtime needs.

### 2.3. Recording a Baseline

Before editing the Dockerfile, record:

- Image size via `docker image inspect` or `docker image ls`.
- Layer count and large layers via `docker image history`.
- File count and large directories inside the image filesystem.
- Build context size and build duration.
- Image pull and unpack time on the deployment environment if available.
- Functional test results and runtime dependency checks.

After optimizing, measure again using the same method and environment. This lets you confirm the change helps without breaking the application.

## 3. Reducing Data Right at the Build Context

The build context is the builder's input. When running:

```bash
docker build -t my-service:1.0 .
```

the dot selects the current directory as context. The builder must read and transfer data within that scope, slowing builds if the directory holds many unrelated files. Unneeded files also risk being copied accidentally into the image by `COPY . .`.

### 3.1. Designing .dockerignore

A `.dockerignore` file at the build context root excludes paths that need not be sent to the builder.

Node.js example:

```text
.git
.github
node_modules
coverage
dist
build
*.log
.env
.env.*
npm-debug.log*
.DS_Store
```

Java example:

```text
.git
.idea
.vscode
target
.gradle
build
*.log
.env
.env.*
.DS_Store
```

These templates are starting points and must match your build process. If the Dockerfile needs built artifacts from `target/` or `dist/`, do not exclude that directory before the builder reads them. Either adjust the build context or compile inside a build stage instead of relying on local output directories.

Keep the following out of the context if unnecessary:

- `.git` and repository history when the build does not need them.
- Locally installed dependency directories such as `node_modules` or `.venv`.
- Test results, coverage, logs, and caches.
- IDE metadata, temporary files, backups, and OS files.
- Secrets such as `.env`, private keys, tokens, or credentials.

`.dockerignore` shrinks data sent to the builder and prevents `COPY` from grabbing wrong sources. It is not a complete secret management mechanism. If a secret ever enters the context, ensure no command or build step writes it into a layer.

### 3.2. Copy Only What Is Needed

`COPY . .` is convenient but can pull many unnecessary files into the image. Replace it with intentional paths:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
COPY config/ ./config/
```

This clarifies what enters the image and keeps unrelated file edits from invalidating caches. However, if the application needs extra files such as migrations, templates, or public certificates, include them explicitly and test the image after building.

You can combine multiple sources into one `COPY` when they share a destination and lifecycle. Do not merge everything into a single `COPY` just to shorten the Dockerfile: separating dependency groups from source code generally yields better caching. The goal is reducing unneeded files in the image and structuring layers sensibly.

## 4. Separating Build Dependencies from Runtime Dependencies

Application dependencies generally fall into two groups:

- **Build dependencies:** compilers, SDKs, package managers, headers, code generators, test runners, and tools needed only to build artifacts.
- **Runtime dependencies:** dynamic libraries, language runtimes, CA certificates, timezone data, or files required to execute the application.

Production images generally do not need to keep build dependencies. Multi-stage builds let you install build tools in early stages and copy only required artifacts and runtime dependencies into the final stage.

General example:

```dockerfile
FROM build-image AS build
WORKDIR /src
COPY . .
RUN build-command

FROM runtime-image
WORKDIR /app
COPY --from=build /src/output/app /app/app
ENTRYPOINT ["/app/app"]
```

The final stage does not inherit the build stage's filesystem. Only data copied via `COPY --from` appears in the final image alongside the runtime base image contents. This is an effective way to exclude compilers, source trees, and caches from published images.

Do not remove a library merely because it is not a direct manifest dependency. Binaries may rely on native libraries, fonts, CA certificates, or runtime data that the app does not bundle itself. Test the final image and check dynamic dependencies before releasing.

## 5. Optimizing Dependencies by Ecosystem

### 5.1. Node.js

Node.js projects typically have build, test, and runtime dependencies. You can install production dependencies in the runtime stage or use multi-stage builds to retain only needed `node_modules`.

Example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force
COPY --from=build /app/dist ./dist
CMD ["node", "dist/server.js"]
```

`npm ci` installs from the lockfile for repeatable builds. `--omit=dev` omits development dependencies from the installed tree. Verify packages are placed in the right groups in `package.json`: a package needed at runtime that was listed under `devDependencies` will be missing from the final image.

If the build output bundles all dependencies, the runtime stage may need only the built output. If the app requires `node_modules` at runtime, copy or install only the production dependency tree and needed runtime files. Do not copy the whole folder from the build stage if it carries compilers, test fixtures, caches, or dev packages.

### 5.2. Python

Python images can bloat from compilers, headers, wheel caches, and native packages. Use a virtual environment in the build stage and copy the installed environment to runtime if paths, Python version, and system libraries match.

General example:

```dockerfile
FROM python:3.12-slim AS build
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/src ./src
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "src"]
```

Copying a virtual environment works when build and runtime share compatible base images, Python versions, and interpreter paths. If packages include native extensions, runtime must have the required shared libraries. Some packages need a compiler at build time but only a runtime shared library when running; install the right runtime library in the final stage.

`pip install --no-cache-dir` avoids storing package download caches in the image. Use lockfiles or pinned dependency versions for reproducible builds.

### 5.3. Java

For Java, Maven or Gradle and the JDK are usually needed only in the build stage. The runtime image typically needs only a matching JRE and the packaged artifact.

Maven example:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B dependency:go-offline
COPY src/ src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

The final stage contains no Maven, JDK compiler, or source code. If the application needs config files, migrations, truststores, or other assets, copy those exact files.

For Java applications, consider `jlink` to create a custom Java runtime containing only needed modules. Verify which modules the app and libraries access via reflection or service loading; an overly trimmed runtime can trigger failures only on rarely exercised code paths.

### 5.4. Go and Statically Compiled Binaries

Go often lets you compile a binary that runs on a small image. Example:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM scratch
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
USER 65532:65532
ENTRYPOINT ["/server"]
```

`-trimpath` strips build paths from the binary; `-s -w` strips certain symbol/debug information to shrink size. `CGO_ENABLED=0` can produce a libc-independent binary in some projects, though it does not suit apps needing CGO or native libraries. Verify the binary runs on the intended runtime base.

A `scratch` image is empty, so it has no shell, package manager, CA certificates, or timezone database. The example copies CA certificates because the app may need TLS connections. If the app needs timezone data, DNS behavior, or other system files, add those exact components or use a minimal base image that provides them.

## 6. Reducing OS Packages and Install Caches

Package managers typically download indexes and archives before installing packages. If caches or indexes are unneeded at runtime, avoid keeping them in the image.

### 6.1. Debian and Ubuntu

Example:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Place `apt-get update`, `apt-get install`, and package list cleanup in the same `RUN` so index files are not persisted in a separate layer. `--no-install-recommends` skips unnecessary recommended packages. Install `curl` only if the app truly needs it at runtime; inspection tools can live in a separate stage.

Do not install compilers or headers in the runtime image if needed only for building. Install them in the build stage and transfer artifacts to the final stage.

### 6.2. Alpine

With Alpine, you can use:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

`--no-cache` avoids storing the package index as a normal install cache. Install only needed runtime packages. Do not pick Alpine solely for smaller image size: Alpine uses musl libc, while many binaries or native packages are built for glibc. Check compatibility before switching base images.

### 6.3. Do Not Delete Data in a Later Layer Expecting Image Shrinkage

Ineffective example:

```dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y build-essential
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
```

Each command creates a separate layer. Deleting in a later layer adds a filesystem change that hides old files, yet data written in earlier layers remains inside the image. Instead, install and clean up in the same `RUN`, or use multi-stage builds to keep build dependencies out of the runtime stage.

## 7. Choosing a Base Image Based on Runtime Needs

The base image directly affects size, compatibility, and maintainability. Options include:

| Base Image Type | Pros | Considerations |
|---|---|---|
| Full distro image | Rich tools and libraries, convenient debugging | Often includes many packages unneeded at runtime |
| Slim variant | Fewer base packages while keeping a familiar environment | May omit utilities or libraries the app expects |
| Alpine | Small footprint, lightweight package manager | Uses musl; verify binaries and native dependencies |
| Distroless | Keeps only runtime and needed parts, minimal admin tools | No shell/package manager; requires alternative debugging workflows |
| `scratch` | No base OS filesystem, very small | Suits only self-contained artifacts or binaries with explicitly supplied data |

Do not choose a base image purely by size numbers. Consider CPU architecture, libc, native libraries, CA certificates, timezone, user setup, security updates, and vendor support. A tiny image missing a required library or unmaintained upstream can increase operational risk.

Use explicit version tags or digests when reproducibility is needed. Update base images periodically under vulnerability management policies; do not freeze an old digest indefinitely just to keep builds identical.

## 8. Optimizing File Count in the Final Image

The goal is for the final image to contain exactly the runtime, artifacts, and data the application needs.

Files that can usually be removed:

- Source code if the artifact is compiled and runtime does not need source.
- Tests, fixtures, mock data, benchmarks, and coverage reports.
- Compilers, SDKs, headers, build tools, and package managers needed only in the build stage.
- Caches from npm, pip, Maven, Gradle, or OS package managers.
- Logs, temporary files, crash dumps, and backups created during the build.
- IDE metadata, `.git`, developer docs, and CI scripts.
- Duplicate artifacts or unused dependencies.

Do not remove blindly:

- CA certificates if the application uses TLS.
- Native libraries required by the binary at runtime.
- Timezone data if the application handles timezones and the image lacks an alternative.
- Fonts, locales, or system data the workload actually uses.
- Migrations, templates, schemas, static assets, or config files needed at runtime.
- Users/groups or runtime directories requiring app permissions.

For directories with many small files, determine whether the application genuinely needs all of them. You can exclude test fixtures from the image, bundle static assets into artifacts if the framework supports it, or copy only used modules. Packing into an archive does not automatically reduce unpacked file count; if runtime reads individual files, the final filesystem still holds them.

## 9. Organizing Layers and COPY for Cache Efficiency

Image size and build speed are related but not identical. A Dockerfile can yield a small image yet build slowly because dependencies keep re-downloading; conversely, good caching does not guarantee a small output image.

Order instructions by rate of change:

1. Base image and build tools.
2. Dependency manifests or lockfiles.
3. Dependency installation.
4. Frequently changing source code.
5. Artifact compilation/build.
6. Transferring artifacts and runtime dependencies to the final stage.

Example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

When only source code is edited, the builder can reuse the dependency installation layer if manifests and lockfiles stay unchanged. Keep `.git`, logs, test outputs, and local caches out of `COPY . .` when unneeded.

With BuildKit, use cache mounts to keep package manager caches outside the image filesystem:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src/ ./src/
RUN npm run build
```

Cache mounts reuse downloaded data across builds without baking that cache into image layers. Caches may be cleared or unshared across builders; builds must still work when the cache is empty.

## 10. Do Not Confuse Image Size with Build Cache

Builders store caches of build steps to accelerate future builds. Caches can hold intermediate layers, package downloads, or artifacts from build stages absent from the final image.

That data consumes disk space on the build host, yet is not necessarily pushed with the final image to a registry. When assessing size, distinguish:

- Final published image size.
- Builder cache and intermediate stage storage.
- Container writable layer size at runtime.
- Volume or bind mount storage holding application data.

Inspect builder resource usage:

```bash
docker system df
docker buildx du
```

`docker system df` shows Docker resource usage across images, containers, volumes, and build cache. `docker buildx du` shows cache disk usage for the selected builder. Verify the active builder/context before cleaning cache.

Do not run `prune` expecting it to shrink an image. Pruning build cache frees disk space on the build machine, but does not alter the contents of already-published images. Before running `prune`, confirm scope and impact on caches needed by other builds.

## 11. Re-Measuring and Verifying the Image After Optimization

After each change, build under a new tag for easy comparison:

```bash
docker build -t my-service:optimized .
docker image ls my-service
docker image history my-service:optimized
docker image inspect --format '{{.Size}}' my-service:optimized
```

Inspect filesystem contents and dependencies in the final image. You can launch a container with a temporary entrypoint to list directories or inspect binaries:

```bash
docker run --rm --entrypoint sh my-service:optimized -c 'find /app -type f | wc -l'
```

This works only if the image includes a shell and `find`. For distroless or `scratch`, use an image analysis tool on the host or build a separate debug stage to inspect.

Do not stop at seeing a smaller image. Verify:

- Entrypoint and command run properly.
- The app reads config, templates, and static assets.
- TLS connections succeed if required by the workload.
- Native dependencies load properly.
- Health checks pass in the final image.
- The non-privileged user can read and write required directories.
- The app shuts down cleanly and handles signals properly.
- Critical features work on the target CPU architecture.

In CI pipelines, track image size and dependency scan results per version to monitor trends. Size thresholds can act as warning signals, taking into account feature additions, base image changes, and runtime needs.

## 12. Consolidated Example: Shrinking a Web Service Image

Suppose the initial Dockerfile is:

```dockerfile
FROM node:22
WORKDIR /app
COPY . .
RUN npm install
RUN npm run build
EXPOSE 3000
CMD ["npm", "start"]
```

This setup can pull the entire build context into the image, install dev dependencies, and keep build tools in the final image. The final image also relies on `npm start` and the full source tree.

Reorganize into two stages:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
COPY config/ ./config/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --from=build /app/dist/ ./dist/
COPY --from=build /app/config/ ./config/

USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Paired with `.dockerignore`:

```text
.git
node_modules
coverage
test
tests
docs
*.log
.env
.env.*
.DS_Store
```

Tailor the example to the real application layout. If `dist` already contains config or static assets, avoid copying them twice. If runtime needs native packages, ensure the final base image includes matching system libraries. If the app does not need a separate `config/`, remove that `COPY`. Verify `package.json` to ensure runtime commands do not require dev dependencies.

Build and compare:

```bash
docker build -t web-service:before .
docker build -t web-service:optimized .
docker image history web-service:before
docker image history web-service:optimized
docker image ls web-service
```

In practice, keep the baseline's tag or digest before rebuilding so comparison outputs are not overwritten. Re-measure build time, file count, and runtime behavior as well. The goal is removing unnecessary parts while preserving full application behavior.

## 13. Common Mistakes During Optimization

**Smaller image, yet the app fails to start.** Native libraries, CA certificates, timezone data, configs, or required assets may have been dropped. Check logs and actual dependencies in the final image.

**`COPY` misses artifacts after adding `.dockerignore`.** Ignore rules excluded a directory the Dockerfile needed. Adjust the context or compile in a dedicated stage.

**Cleaned caches, yet the image stays large.** Caches deleted in a later layer do not erase data written in an earlier layer. Combine installation and cleanup in one `RUN` or use multi-stage builds.

**Switching to Alpine breaks the binary.** Binaries or native packages may depend on glibc while Alpine uses musl. Pick a compatible base image or rebuild the artifact for the target environment.

**Final image still contains compilers and test tools.** The Dockerfile may end on a build stage or copy the entire build directory. Create a dedicated runtime stage and copy only needed artifacts.

**Fast build, yet output image is not small.** Caching only reduces repeated work. Inspect layers, dependencies, and the final filesystem to locate unnecessary data.

**Smaller image, yet download time barely shrinks.** Registries transfer compressed layers and can reuse layers already present on nodes. Compare compressed transfer size, layer caching, and filesystem size instead of a single metric.

**Removing dependencies breaks rarely used features.** Run critical functional tests, check native libraries, and test runtime paths such as TLS, locale, migrations, plugins, or dynamic loading.

## 14. Repeatable Optimization Workflow

Apply this workflow to each image:

1. **Measure baseline:** record image size, large layers, build context, file count, build duration, and functional test results.
2. **Shrink context:** add or refine `.dockerignore`, excluding secrets and unneeded development files.
3. **Narrow `COPY` inputs:** copy only required manifests, source, and assets in logical groups.
4. **Classify dependencies:** separate build, test, and runtime dependencies.
5. **Split stages:** use multi-stage builds to keep compilers, SDKs, source trees, and build tools out of the final image.
6. **Trim OS packages:** install only required runtime libraries and avoid keeping caches and package indexes.
7. **Pick an appropriate base image:** weigh compatibility, security, debuggability, and update support.
8. **Inspect file count and layers:** find leftover data, large layers, and files deleted in later layers.
9. **Test the final image:** verify app startup, health checks, TLS, permissions, dependencies, and shutdown.
10. **Re-measure:** compare against the baseline and record results by tag or digest.

Optimization is a measurement-driven process. A change is beneficial only when the image meets runtime requirements, builds remain reproducible, and size or time reductions are backed by metrics.

## 15. Conclusion

Optimizing file count, dependencies, and output image size starts with controlling the build context, copying only needed data, separating build dependencies from runtime dependencies, and keeping only essential components in the final stage. `.dockerignore`, `COPY` ordering, cache-free package installation, multi-stage builds, and an appropriate base image are key tools.

Measure the image and layers before making changes, inspect the final filesystem after building, and test thoroughly on the target environment. A smaller image is valuable only when the application still works reliably, can be updated safely, and deploys consistently.
