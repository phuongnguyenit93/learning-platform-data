# Image Build, Cache Optimization, and Multi-Stage Build Organization

## Multi-Stage Builds to Separate the Compilation Environment from Runtime

A multi-stage build is a way of organizing a Dockerfile into multiple build stages, each beginning with a `FROM` instruction. One stage can include compilers, SDKs, package managers, source code, and testing tools; the final stage receives only the artifacts needed to run the application. As a result, the runtime image does not carry the entire compilation environment, reducing image size, shrinking the attack surface, and establishing a clear boundary between building software and running software.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Multi-stage builds connect those topics at image creation time: compiling in an appropriate environment, then packaging the artifact with the exact runtime dependencies required for containers to run safely and consistently.

### 1. Why Separate the Build Environment from Runtime?

The build environment and runtime environment usually have different requirements.

| Build Environment | Runtime Environment |
|---|---|
| Compiler, SDK, build tools, package manager | Runtime needed to execute the application |
| Source code, tests, header files, build cache | Binary, JAR, static assets, or output artifacts |
| Debugging and code analysis tools | Required runtime libraries and certificates |
| May need write permissions to produce artifacts | Should have minimal filesystem and privileges |
| Typically large and changes frequently | Should be small, stable, and easy to update |

If a single image is used for both phases, the final image may contain compilers, source code, dependency caches, and tools unnecessary at runtime. These components increase download size, storage usage, and the number of packages requiring patching. They can also provide extra tools to an attacker if the application is compromised.

Multi-stage builds let you use a full build image in early stages and a smaller runtime image in the final stage. Only files copied via `COPY --from` enter the destination stage's filesystem. Earlier stages do not automatically become part of the final image.

### 2. Basic Structure of a Multi-Stage Build

Each `FROM` instruction begins a new stage. You can name a stage using `AS` and reference that name in later instructions:

```dockerfile
FROM build-image AS build
# Install tools, copy source, and produce artifact

FROM runtime-image AS runtime
# Copy only the artifact needed to run
COPY --from=build /path/to/artifact /app/artifact
```

Example with a Go application:

```dockerfile
# Stage 1: compile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

# Stage 2: runtime
FROM alpine:3.20 AS runtime
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

The `build` stage uses the Go SDK and source code to produce the binary. The `runtime` stage starts from a fresh image and receives only the output binary. The Go SDK, source code, and module cache directory are excluded from the runtime image filesystem.

Stage names like `build` and `runtime` make Dockerfiles readable and avoid relying on stage indices. You can use `COPY --from=0` to reference the first stage, but named stages are clearer and less brittle when adding or reordering stages.

### 3. How Does Docker Process Stages?

A multi-stage Dockerfile is read in order. Each `FROM` creates a new build environment with its own base image. Stages can be independent or inherit from a previous stage by using that stage's name in `FROM`.

```mermaid
flowchart TD
    A[Source code] --> B[Stage build: SDK + compiler + dependencies]
    B --> C[Artifact: binary / JAR / static files]
    C --> D[Stage runtime: minimal base image]
    D --> E[COPY --from=build]
    E --> F[Final image]
    F --> G[Container runtime]
```

Key concepts:

- `FROM image AS name`: creates a new stage from a base image and assigns it a name.
- `COPY --from=name`: copies files or directories from the specified stage's filesystem.
- `FROM previous-stage AS next-stage`: creates a new stage based on the previous stage's filesystem and configuration, allowing additional steps.
- `--target name`: tells the builder to stop at a specific stage instead of building the final stage.
- Stages not referenced by the final or target stage may not need to be built, depending on the dependency graph and chosen target.

`COPY --from` only copies the specified path. It does not automatically bring along dynamic libraries, configuration files, CA certificates, timezone databases, or other runtime dependencies needed by the artifact. The Dockerfile author must identify the program's actual dependencies and provide them in the final stage.

### 4. Java Example: Maven Build and JRE Runtime

Java applications typically require a JDK, Maven, or Gradle to compile, while running the JAR only requires a compatible Java Runtime. Multi-stage builds separate those two environments:

```dockerfile
# Build stage: Maven and JDK
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Download dependencies first to leverage caching when source changes
COPY pom.xml .
RUN mvn -B -q dependency:go-offline

# Compile and package the application
COPY src ./src
RUN mvn -B -DskipTests package

# Runtime stage: JRE only
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN useradd --system --uid 10001 --no-create-home app
COPY --from=build --chown=10001:10001 \
  /workspace/target/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The `build` stage uses Maven and the JDK to resolve dependencies and create the JAR. The `runtime` stage uses a JRE, copies only the runnable JAR, and runs under a non-privileged UID. The runtime image contains neither Maven, the compiler, nor application source code.

The JAR filename in the example is `/workspace/target/app.jar`; real projects may produce different filenames based on `artifactId` and `version`. Check build outputs or configure Maven to use the right path.

If the Java application requires fonts, a timezone database, native libraries, or extra CA certificates, those components must be installed or copied into the runtime image. A JRE does not equate to every OS dependency an application might need.

### 5. Node.js Example: Dependency Build and Runtime

Frontend or Node.js applications may need compilers, packages, and dev dependencies during the build phase. The runtime stage needs only the built output and production dependencies.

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
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

The `build` stage installs full dependencies to create output in `dist`. The `runtime` stage installs production dependencies and copies only the required output. Depending on the application, you may also need to copy templates, migrations, static assets, or generated files. If a frontend app is served by a static web server, the runtime stage can use Nginx or a lightweight web server instead of Node.js.

Note that `npm ci --omit=dev` in the `runtime` stage still requires `package.json` and an appropriate lockfile. If the app has native addons, the runtime needs the OS libraries those addons link against; simply copying `node_modules` from the build stage may not suffice if the two stages differ in architecture or ABI.

### 6. Choosing an Appropriate Runtime Image

The runtime image should be small and contain only necessary components, but you should not pick an image by size alone. The runtime image must be compatible with the artifact, libc, CPU architecture, certificates, timezone, and operational requirements.

| Runtime Image Type | Characteristics | When Suitable |
|---|---|---|
| Full runtime image | Includes shell, package manager, and many utilities | Applications needing common system libraries or debugging in controlled environments |
| Slim/minimal image | Strips out unnecessary tools and packages | Production services wanting smaller size while keeping a familiar Linux environment |
| Distroless | Contains only runtime and required dependencies, usually no shell or package manager | Well-packaged applications with external debugging and observability workflows |
| `scratch` | Empty filesystem, no shell or OS libraries | Self-contained or static binaries with verified dependencies |

For a statically built Go binary, `scratch` can be used:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" \
  -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
  /etc/ssl/certs/ca-certificates.crt
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
```

`scratch` provides no shell, user database, CA certificates, or timezone data. The example copies the CA bundle from the build stage so the application can verify TLS server certificates when making HTTPS calls. Depending on the workload, you may need timezone files, locale data, or user configuration. `CGO_ENABLED=0` is suitable only when the app and its dependencies can build without CGO; verify the binary and actual behavior.

If the application needs libc or native libraries, choose a compatible runtime image such as Alpine/musl or Debian/glibc depending on the artifact. A binary built on Alpine may not run directly on a Debian image or vice versa if they rely on different ABIs.

### 7. Copying the Right Artifacts and Runtime Dependencies

`COPY --from` is the handoff boundary between the build stage and runtime stage. Copy only what the process needs:

```dockerfile
COPY --from=build /out/server /usr/local/bin/server
COPY --from=build /out/static /app/static
COPY --from=build /out/config-default.yml /app/config-default.yml
```

Do not copy the entire build directory if it contains source code, caches, test reports, credentials, or toolchains not needed at runtime. At the same time, do not omit runtime files such as:

- Shared libraries required by dynamically linked binaries.
- CA certificate bundles if the app makes HTTPS calls.
- Static assets, templates, schemas, or migrations needed at runtime.
- Default configuration files containing no secrets.
- Users/groups or directories the process needs to read/write.
- Runtime data such as timezone databases if used by the app.

You can run `ldd` on dynamically linked Linux binaries to check shared library dependencies in a compatible environment. For static binaries or `scratch` images, verify by running inside the actual runtime image. Do not assume `ldd` is available in the final image; inspect in the build stage or with a dedicated analysis tool.

### 8. Organizing Shared Stages and Test Stages

Multi-stage builds are not limited to `build` and `runtime`. You can create dedicated stages for linting, unit tests, integration tests, or documentation packaging. Stages can share cached dependencies:

```dockerfile
FROM golang:1.23-alpine AS base
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

FROM base AS test
RUN go test ./...

FROM base AS build
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

You can instruct the builder to run the `test` stage:

```bash
docker build --target test -t app:test .
```

Building target `runtime` does not automatically depend on stage `test` in the example above, so the pipeline should run tests as a separate step or design the stage graph so the runtime artifact depends on test execution. Simply declaring a `test` stage does not mean every `docker build` command runs tests.

If you want to force the `runtime` stage to depend on the `test` stage, you can inherit stages or copy a marker artifact from the test stage, though that must be weighed carefully to avoid bringing test files into runtime. In CI/CD, it is usually clearer for the pipeline to call `docker build --target test`, check the exit code, and then build/publish the `runtime` target.

### 9. Optimizing Cache in Multi-Stage Builds

Docker build caching depends on instructions and relevant inputs. Ordering `COPY` sensibly lets dependency layers be reused when source code changes.

Unoptimized example:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Any change in source code can invalidate `COPY . .`, forcing `npm ci` to rerun. Better organization:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Dependencies are reinstalled only when manifests or lockfiles change. Source code edits do not unnecessarily invalidate the dependency layer cache.

With BuildKit, you can use cache mounts for package managers:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY . .
RUN npm run build
```

Cache mounts store cache outside image filesystem layers; cached data can be reused across builds on supporting builders. Cache is not a runtime artifact and is not included in the final image when used solely as a cache mount.

### 10. Build Arguments, Platform, and Cross-Compilation

`ARG` can select toolchain versions or build configurations. With BuildKit, automatic variables such as `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDARCH`, and `TARGETARCH` help create binaries for the target architecture.

Example cross-compiling Go:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.23-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

The `build` stage runs on the builder's architecture to use a native compiler, while `TARGETOS`/`TARGETARCH` determine the target platform of the binary. The `runtime` stage is built for the target platform per Buildx settings. With CGO or native dependencies, cross-compilation is more complex and requires matching toolchains or cross-compilers.

Multi-architecture build:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0 \
  --push .
```

Multi-platform builds create a manifest list/image index referencing the appropriate image per architecture. Verify that binaries, runtime images, and native dependencies are compatible with every published platform.

### 11. Secrets and Sensitive Data in Build Stages

A build stage may need tokens to fetch private dependencies or access registries. Do not place tokens in `ARG`, `ENV`, `COPY`, or commands that write credentials to filesystem layers. With BuildKit, use secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
```

Build with a secret:

```bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-static:1.0 .
```

A secret mount supplies the file only to the instruction that needs it and does not automatically become an image layer. However, a build command can still accidentally print secrets to logs or copy secret contents into artifacts; ensure scripts do not do so. Multi-stage builds keep build tooling and temporary files out of the runtime image, but they do not automatically erase credentials already written into build layers or builder caches.

### 12. User Permissions and Runtime Filesystem

The runtime stage should run with least privilege. Create a non-privileged user or use an appropriate numeric UID/GID, then ensure application files and writable directories have accurate permissions.

```dockerfile
FROM alpine:3.20 AS runtime
RUN addgroup -S app && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown -R app:app /var/lib/app

COPY --from=build --chown=app:app /out/server /usr/local/bin/server
USER app
VOLUME ["/var/lib/app"]
ENTRYPOINT ["/usr/local/bin/server"]
```

`USER` affects the user running subsequent instructions in the Dockerfile and the default process when the container runs. If the application needs to persist data, attach a volume and manage owner/group accordingly. Do not rely on the container's writable layer to store data that must survive container removal and recreation.

Some distroless or scratch images lack user-creation utilities. You can set `USER 10001:10001` directly if the app does not require username lookups, though you should check filesystem permissions, group mapping, and whether application libraries read user information.

### 13. Build Targets and Using Stages for Debugging

The build stage can keep compilers, shells, and debugging tools without putting them into the runtime image. During development, you can build a `build` or `debug` target to inspect artifacts:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM build AS debug
RUN apk add --no-cache curl bind-tools
CMD ["sh"]

FROM alpine:3.20 AS runtime
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Build the `debug` stage:

```bash
docker build --target debug -t app:debug .
```

Build the default `runtime` stage:

```bash
docker build --target runtime -t app:1.0 .
```

Do not deploy a debug image to production if it contains compilers, shells, or unnecessary tools. A debug target can be used in controlled test environments for diagnostics without bloating the release image.

### 14. Common Mistakes When Separating Build and Runtime

| Symptom | Common Cause | How to Check/Fix |
|---|---|---|
| Binary fails to run in runtime image | Missing shared library or wrong libc/ABI | Check dependencies, build statically if appropriate, or choose a compatible runtime base |
| Config file not found | Copied only the binary while omitting required runtime files | List artifacts and add `COPY --from` with exact paths |
| HTTPS certificate errors | Minimal runtime image lacks CA bundle | Install or copy required CA certificates |
| Permission denied errors | Runtime UID lacks read/write rights on files or directories | Use `COPY --chown`, create directories with proper ownership, and check volume permissions |
| Final image is still large | Copied the entire build directory or used an overly full runtime base | Copy only needed artifacts, pick an appropriate runtime, and inspect layer sizes |
| Source edits trigger dependency reinstall | `COPY . .` placed before package install | Copy manifests/lockfiles first, install dependencies, then copy source |
| Runtime lacks debug tools | Chose minimal image without shell/package manager | Use a debug target or external debug tools; do not add unneeded tools to production images |
| Runtime stage does not see `ARG` | `ARG` declared in another stage or out of scope | Redeclare `ARG` in the stage where it is used |
| Target build does not run tests | `test` stage is not in the target's dependency graph | Run the `test` target separately in CI or make dependencies explicit |
| Binary has wrong architecture | Built for builder platform without specifying target | Use `TARGETOS`/`TARGETARCH` or Buildx multi-platform properly |

### 15. Workflow for Building Multi-Stage Images in CI/CD

A practical workflow can follow these steps:

1. **Lock build inputs:** source revision, lockfile, base image version/digest, and target platform.
2. **Create build stage:** install toolchains and dependencies, use caching appropriately, and keep secrets out of layers.
3. **Run tests:** linting, unit tests, and required checks before packaging runtime.
4. **Produce artifacts:** compile binaries, JARs, or static assets into a dedicated output directory.
5. **Create runtime stage:** choose a compatible base image and copy only required artifacts and runtime dependencies.
6. **Configure security:** run as non-root, restrict filesystem access, and avoid unnecessary packages and tools.
7. **Verify final image:** confirm command, user, files, dependencies, health checks, and startup behavior.
8. **Package and distribute:** apply version tags, push the image, and record the digest.
9. **Deploy the same artifact:** promote the exact image digest across staging and production, supplying configuration/secrets separately at runtime.

The build stage and runtime stage should be verified independently. Success in compilation does not guarantee the runtime image has every dependency; run smoke tests on the final image itself, ideally in an environment matching deployment.

### 16. Multi-Stage Dockerfile Design Checklist

- [ ] Each stage has a clear responsibility and readable name.
- [ ] Toolchains, compilers, source, and test dependencies exist only in stages that need them.
- [ ] Artifacts are created at predictable paths and copied accurately to runtime.
- [ ] Runtime base image is compatible with artifact architecture, ABI, and dependencies.
- [ ] CA certificates, timezone data, native libraries, and needed runtime files are provided.
- [ ] Runtime user has no higher privileges than required by the application.
- [ ] No secrets are placed in build arguments, image layers, or logs.
- [ ] Dependency caching is structured for reuse when source changes.
- [ ] Test stage is invoked explicitly in the pipeline and not accidentally skipped.
- [ ] Final image has been tested, scanned, and verified before pushing.
- [ ] Pipeline records artifact version, revision, platform, and digest.

Multi-stage builds separate software construction from software execution by using multiple stages in one Dockerfile and transferring only needed artifacts to the final stage. This organization yields smaller runtime images, fewer unnecessary tools and packages, better cache utilization, and a clearer boundary between build and deploy. Benefits are achieved only when the runtime stage still contains every dependency needed to run, matches the artifact, and is tested as the exact image heading to production.
