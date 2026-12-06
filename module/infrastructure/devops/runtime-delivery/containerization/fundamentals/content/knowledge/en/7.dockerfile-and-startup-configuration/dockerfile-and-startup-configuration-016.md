# Stage Reusability and Naming Stages in a Dockerfile

## 1. Objectives and scope

Multi-stage Dockerfiles split the image creation process into multiple purpose-built stages. One stage can prepare dependencies, another can run tests, another can compile the application, while the final stage holds only the components needed to run in production. Stages can inherit from earlier stages or pull artifacts from other stages.

Stage reusability avoids repeating identical setup steps, keeps build and test environments consistent, and supports producing multiple image variants from a single source tree. Naming stages clearly makes Dockerfiles easy to read, easy to maintain, and independent of declaration order.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, focusing on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Multi-stage builds help produce lean runtime images, reduce unnecessary components, and clarify the path from source code to deployed artifacts.

After this lesson, learners will be able to:

- Explain stages in a Dockerfile and dependencies between stages.
- Name stages with the `AS` syntax and reference stages by name.
- Reuse a stage as the base for another stage or pull artifacts via `COPY --from`.
- Create build targets such as `test`, `build`, and `runtime` from a single Dockerfile.
- Distinguish stage reusability from build cache and shared layers.
- Design multi-stage Dockerfiles that are readable, maintainable, and CI/CD-friendly.

## 2. What is a stage in a Dockerfile?

A stage begins with a `FROM` instruction. Subsequent instructions such as `WORKDIR`, `COPY`, `RUN`, `ENV`, `ARG`, `USER`, and other configuration directives apply within that stage until the next `FROM` or the end of the Dockerfile.

Example with two stages:

~~~dockerfile
FROM golang:1.24-alpine
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=0 /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

The first stage uses a Go image to compile the program. The second stage uses Alpine as the runtime environment and pulls only the executable file from the first stage. Compilers, source trees, and build tools do not enter the final stage's filesystem unless explicitly copied.

Each `FROM` starts a new stage. A stage can start from:

- A base image from a registry, such as `alpine`, `nginx`, or `golang`.
- A stage previously declared in the same Dockerfile.
- An external image referenced directly via `COPY --from`.
- A named build context supplied to the builder in supporting build setups.

A stage is a unit within the build process. It is not a running container, and stage names do not become container or image names when running the application.

## 3. Naming stages with AS

### 3.1. Basic syntax

You can name a stage right after the base image using the `AS` keyword:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server
~~~

In this example, `build` is the stage name. The stage name can be referenced in later stages to inherit its filesystem or act as a source for `COPY --from`.

Helpful conventions:

- Use short, purpose-descriptive names such as `deps`, `test`, `build`, `package`, `runtime`.
- Write stage names in lowercase for consistency and readability.
- Each name should express one primary responsibility.
- Avoid generic names like `stage1`, `temp`, or `final` when a more specific name works.
- Never reuse the same stage name; unique names keep references clear and prevent confusion.

A stage name is an identifier scoped inside the Dockerfile. It does not need to match the image name or tag passed with `-t`.

### 3.2. Why use names instead of indices?

Docker allows referencing stages by 0-based numeric position. Example:

~~~dockerfile
FROM golang:1.24-alpine
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=0 /out/server /usr/local/bin/server
~~~

Numeric indices work, yet adding or reordering stages shifts indices and easily breaks references. Naming stages makes intent explicit:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /usr/local/bin/server
~~~

When the `build` stage moves inside the Dockerfile, the `build` reference stays valid. Role-based names also tell readers immediately where files come from.

### 3.3. Stage name vs. target name

A stage name can be passed to `--target` to instruct the builder to stop at a specific stage:

~~~bash
docker build --target build -t orders-api:build .
~~~

Here `build` is the stage name and also the selected target. The tag `orders-api:build` is the output image name chosen by the user. Distinguish three concepts:

| Concept | Example | Role |
|---|---|---|
| Stage name | `build` | Stage identifier inside the Dockerfile |
| Build target | `--target build` | Selects which stage to build as the output |
| Image tag | `orders-api:build` | Reference name for the resulting image |

## 4. Two ways to reuse stages

There are two common ways for one stage to use the outputs of another stage.

### 4.1. Using a stage as a base with FROM

A stage can start from a previously named stage:

~~~dockerfile
FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM base AS test
COPY . .
RUN npm test

FROM base AS build
COPY . .
RUN npm run build
~~~

Both `test` and `build` inherit the filesystem, `WORKDIR`, and settings created in `base`. Dependencies are installed once in `base`, and child stages reuse that result.

When using `FROM base`, the new stage begins from `base`'s state as its base image. Subsequent instructions in the new stage continue adding to or modifying that state. Changes in a child stage never mutate the `base` stage or sibling stages backward.

This fits when multiple stages share a common foundation, such as:

- Pre-installed dependencies.
- Build toolchains and compiler configurations.
- Prepared source code.
- Shared certificates or build utilities.
- Standardized environment settings for test and build.

Note: if the `base` stage includes compilers, package managers, or test tools, stages inheriting from it also carry those components. Never use a build stage directly as a production runtime if the goal is minimizing size and attack surface.

### 4.2. Pulling files from a stage with COPY --from

`COPY --from` copies files or directories from another stage without requiring the receiving stage to inherit the source stage's entire filesystem.

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server
ENTRYPOINT ["/app/server"]
~~~

The `runtime` stage starts independently from Alpine. It pulls only `/out/server` from the `build` stage. Source directories, compilers, caches, and build-only dependencies are not copied into `runtime` unless explicitly instructed.

`COPY --from` can reference:

- A declared stage name, e.g., `COPY --from=build`.
- A stage index, e.g., `COPY --from=0`.
- An external image name, e.g., `COPY --from=nginx:1.27-alpine`.
- A named context passed to the builder where supported.

Source paths inside a stage are resolved from that stage's root filesystem. Destination paths are resolved from `WORKDIR` or written as absolute paths. Verify where artifacts actually reside before copying.

### 4.3. Combining FROM and COPY --from

A Dockerfile can use both mechanisms. `FROM` shares a common foundation and dependencies; `COPY --from` transfers exact required artifacts to an independent stage:

~~~dockerfile
FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM base AS test
COPY . .
RUN npm test

FROM base AS build
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

`test` and `build` inherit dependencies from `base`. `runtime` does not inherit `base`, starting instead from a dedicated Nginx image and copying only the build output directory. This creates a clean separation between development/build environments and production serving environments.

## 5. Reusable multi-stage Dockerfile model

A practical Dockerfile can organize stages by role:

~~~mermaid
flowchart TD
    A["base: runtime build tools and common config"] --> B["deps: install dependencies"]
    B --> C["test: run unit/integration checks"]
    B --> D["build: compile or produce artifacts"]
    D --> E["runtime: production runtime image"]
    D --> F["debug: image with diagnostic tools"]
    C --> G["CI test target"]
    E --> H["Production image"]
    F --> I["Debug image"]
~~~

Each stage has one responsibility, and relationships are expressed via `FROM` or `COPY --from`. Multiple stages can inherit `base` or `deps`; `runtime` pulls only the required artifacts from `build`.

### 5.1. The base stage

The `base` stage normally holds shared configuration such as `WORKDIR`, build environment variables, or common utilities. Do not stuff every tool into `base` just for convenience. Identify which components truly need sharing and which stages should inherit them.

### 5.2. The deps stage

The `deps` stage prepares libraries and packages from manifests/lockfiles. Separating this step from copying all source code preserves build caching when source changes while dependencies remain unchanged.

Example:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
~~~

When package manifests stay unchanged, the builder can reuse the dependency installation output. If manifests change, installation re-runs to reflect updated dependencies.

### 5.3. The test stage

The `test` stage inherits dependencies, copies source code, and executes tests:

~~~dockerfile
FROM deps AS test
COPY . .
RUN npm test
~~~

If tests fail, building the `test` target errors out so the pipeline can halt before publishing images. The `test` stage can install dedicated testing tools if needed; those tools will not automatically appear in the `runtime` stage.

### 5.4. The build stage

The `build` stage generates artifacts from source:

~~~dockerfile
FROM deps AS build
COPY . .
RUN npm run build
~~~

Artifacts can be a `dist` directory, binary file, JAR, frontend bundle, or other compiled output. Know the exact output path so the `runtime` stage can copy it cleanly.

### 5.5. The runtime stage

The `runtime` stage starts from a runtime-appropriate base image and copies only artifacts:

~~~dockerfile
FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

For server applications, `runtime` might be a JRE or a minimal OS image with sufficient runtime libraries. Run as an unprivileged user where feasible, configure ports and health checks properly, and avoid copying source code or compilers if the application does not need them at runtime.

### 5.6. The debug stage

You can define a dedicated `debug` stage to add a shell, `curl`, observability tools, or debug symbols for troubleshooting:

~~~dockerfile
FROM runtime AS debug
USER root
RUN apk add --no-cache curl
USER 101
~~~

The `debug` stage inherits `runtime` and adds tools. Production images can still be built from the `runtime` target without carrying diagnostic utilities. Ensure debug images also follow appropriate privilege policies and are never accidentally published in place of production images.

## 6. Complete example: build, test, and runtime for a Node.js application

The following example shows sharing dependencies between `test` and `build`, then delivering only frontend artifacts into an Nginx image:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS test
COPY . .
RUN npm test

FROM deps AS build
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

Relationships in this example:

- `deps` prepares dependencies.
- `test` inherits `deps`, adds source, and runs tests.
- `build` inherits `deps`, adds source, and generates the `dist` directory.
- `runtime` uses Nginx as its own base and copies only `dist` from `build`.

Build the `test` target:

~~~bash
docker build --target test -t web-app:test .
~~~

Build the `build` target to inspect artifacts:

~~~bash
docker build --target build -t web-app:build .
~~~

Build the default runtime image:

~~~bash
docker build -t web-app:1.0 .
~~~

The final stage in the Dockerfile is `runtime`, so omitting `--target` builds the final stage as the output. In a pipeline, you can build the `test` target first, then build the `runtime` target to produce the release image. If `runtime` does not depend on `test`, building `runtime` does not automatically run tests; the pipeline must invoke the `test` target explicitly as its own step or model the required dependency relationship.

## 7. Selecting a stage with --target

The `--target` flag chooses a stage as the build output:

~~~bash
docker build --target test -t app:test .
docker build --target build -t app:build .
docker build --target runtime -t app:1.0 .
~~~

This lets one Dockerfile serve multiple targets:

| Target | Purpose | Output contents |
|---|---|---|
| `deps` | Verify or warm dependency cache | Environment with dependencies installed |
| `test` | Run tests | Stage with source, dependencies, and test run |
| `build` | Produce artifacts | Build environment and built artifacts |
| `runtime` | Production release | Only components needed to run the app |
| `debug` | Incident investigation | Runtime plus diagnostic tools |

With BuildKit, the builder executes only the stages needed to produce the selected target and can skip stages outside that target's dependency graph. Consequently, an independent `test` stage is not necessarily executed when building the `runtime` target. This is why pipelines must explicitly invoke test targets.

Older builders may process stages differently, such as executing stages preceding the target even without a direct dependency. This difference is one distinction between legacy builders and BuildKit; prefer BuildKit and check the active builder version/configuration.

## 8. Stage reusability and build cache

Stage reusability and caching are related yet distinct concepts.

- **Stage reusability** is designing a Dockerfile so a stage inherits or pulls artifacts from another stage.
- **Build cache** is the builder's mechanism for storing step results and reusing them when corresponding inputs have not changed.
- **Shared layers across images** are filesystem contents that multiple images can reference and reuse when digests match.

Referencing a stage multiple times does not mean every command inside that stage re-runs repeatedly. The builder can reuse cache when cache keys and inputs match. Conversely, even when a Dockerfile has shared stages, modifying dependency manifests or build commands invalidates downstream caches.

Example:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
RUN npm run build

FROM deps AS test
COPY . .
RUN npm test
~~~

Both `build` and `test` can share the cached `npm ci` result. If `package-lock.json` changes, dependency installation must re-run. If only source code changes, the builder can reuse the dependency installation cache while re-running `COPY` and the build/test commands.

### 8.1. Ordering instructions to leverage caching

Dependency manifests typically change far less often than source code. Therefore, copy manifests and install dependencies before copying the full source tree:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
~~~

If `COPY . .` runs before `npm ci`, any change anywhere in the build context can invalidate the dependency installation cache, even edits to files unrelated to dependencies.

A `.dockerignore` file excludes `node_modules`, output directories, repository metadata, logs, and unnecessary files from the build context. This reduces data sent to the builder and prevents unrelated local files from invalidating cache.

### 8.2. Cache mounts are not stage artifacts

BuildKit supports cache mounts for package managers or compilers that benefit from temporary caches:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

Cache mounts keep cached files outside image filesystem layers. They speed up builds, yet they are not runtime dependencies and are not automatically copied into the final image. Application artifacts must still be produced inside the stage and transferred to later stages via `COPY --from` when needed.

## 9. Using external images and named contexts as stages

### 9.1. COPY --from an external image

`COPY --from` is not limited to stages within the same Dockerfile. It can pull files from an external image:

~~~dockerfile
FROM alpine:3.21 AS runtime
COPY --from=nginx:1.27-alpine /etc/nginx/mime.types /etc/nginx/mime.types
~~~

This is useful when pulling an existing artifact or config file from another image without inheriting that entire image. Pin external images by stable tag or digest per supply chain policy to avoid unexpected build changes.

### 9.2. Named build contexts

BuildKit allows supplying named contexts when running `docker buildx build`. A Dockerfile can reference a named context as a source for `COPY --from` where supported.

Illustrative example:

~~~bash
docker buildx build --build-context docs=./documentation .
~~~

Inside the Dockerfile:

~~~dockerfile
FROM nginx:1.27-alpine AS runtime
COPY --from=docs / /usr/share/nginx/html/docs/
~~~

Named contexts separate documentation or auxiliary artifacts from the default build context directory. Match the exact context name passed at build time; if missing, the corresponding `COPY` step fails.

## 10. Stages, ARG, and platform configuration

### 10.1. ARG used in FROM

`ARG` can be declared before `FROM` to parameterize base images:

~~~dockerfile
ARG NODE_IMAGE=node:22-alpine
FROM $NODE_IMAGE AS deps
ARG NODE_IMAGE
WORKDIR /app
~~~

In this example, the stage uses a clearly specified base image. When selecting a base image via build argument, the `ARG` must be in global scope before `FROM` and referenced in `FROM`. To use that value in `RUN` inside the stage, redeclare `ARG` inside the stage.

Stages inheriting from another stage can inherit `ARG` values declared in the parent stage per Dockerfile rules. Explicitly declare `ARG`s needed within stage scope so readers can follow easily.

### 10.2. Build and runtime platforms

When building multi-platform images, you can use automatic platform ARGs such as `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH` with BuildKit. Some compilers support cross-compilation so the build stage executes natively on the builder platform while producing artifacts for the target platform.

Illustrative Go example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Here the `build` stage runs on `BUILDPLATFORM`, while `TARGETOS` and `TARGETARCH` specify the artifact's target platform. The `runtime` stage uses `scratch` and receives only the binary. This assumes the Go app compiles statically under the selected flags; apps requiring native libraries or CGO may need compatible runtime base images and toolchains.

## 11. Common mistakes when reusing stages

| Symptom | Possible cause | Fix |
|---|---|---|
| `COPY --from` cannot find stage | Misspelled stage name or declared out of order | Check spelling and declaration order; use explicit stage names |
| Building `runtime` target skips tests | `test` stage is not in `runtime`'s dependency graph | Invoke `--target test` separately in CI or model the needed dependency |
| Final image contains compiler and source | `runtime` inherited `build` instead of a clean base image | Create a separate `runtime` stage and `COPY --from` only needed artifacts |
| Dependency install cache misses frequently | Copying full source before manifests or overly broad build context | Copy manifests first and use `.dockerignore` |
| Child stage cannot find files | Wrong source path in `COPY --from` | Verify `WORKDIR`, output paths, and the source stage's filesystem |
| Adding a stage breaks references | Used numeric stage indices instead of names | Use `AS` and reference with `COPY --from` by name |
| Stages inherit too many tools | Base stage mixes build and runtime dependencies | Split stages by role and inherit only what is needed |
| Different build targets yield inconsistent results | Unpinned `ENV`/`ARG` or unpinned dependencies | Pin base images, lock dependencies, and declare config explicitly |
| `COPY --from` external image pulls wrong artifact | Wrong source path or wrong source image tag | Inspect source image contents and pin version/digest |

### 11.1. Test stage does not run automatically when building runtime

Suppose a Dockerfile has `test` and `runtime` as branches where `test` inherits `deps`:

~~~dockerfile
FROM deps AS test
COPY . .
RUN npm test

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

If `runtime` does not depend on `test`, the builder does not need to execute `test` to produce `runtime`. CI should invoke both commands:

~~~bash
docker build --target test -t app:test .
docker build --target runtime -t app:1.0 .
~~~

Or structure the dependency graph so mandatory verification sits on the release target's dependency chain. The choice depends on pipeline design and build-time constraints.

### 11.2. Runtime accidentally inherits the build toolchain

If you write:

~~~dockerfile
FROM build AS runtime
COPY . .
ENTRYPOINT ["/app/server"]
~~~

`runtime` inherits the entire filesystem of `build`, including compilers, source code, and build utilities. To keep the final image lean, start `runtime` from a dedicated base image and use `COPY --from=build` for only the required artifacts.

## 12. Process for designing and testing multi-stage Dockerfiles

Follow this sequence:

1. **List artifacts:** identify outputs needed for test, build, runtime, debug, or migrations.
2. **Group shared dependencies:** identify preparation steps needed across multiple stages, such as installing packages or downloading modules.
3. **Name stages by role:** use `deps`, `test`, `build`, `runtime`, and `debug` rather than numeric indices.
4. **Design dependency relationships:** use `FROM stage` to inherit shared state; use `COPY --from` to pull exact artifacts.
5. **Keep runtime minimal:** start from an appropriate base image and copy only runnable files.
6. **Optimize caching:** copy manifests before source, scope the build context, and use cache mounts where suitable.
7. **Define targets:** decide which steps in the pipeline build test, build artifact, runtime, or debug images.
8. **Pin inputs:** lock base images, dependency lockfiles, and external artifact sources for build traceability.
9. **Inspect output images:** inspect the image to verify user, entrypoint, CMD, size, and required files.
10. **Test-run:** start the runtime image and verify health, logs, signals, and behavior on the target platform.

Common inspection commands:

~~~bash
# Build test target
docker build --target test -t app:test .

# Build runtime image
docker build --target runtime -t app:1.0 .

# View detailed build progress (Buildx)
docker buildx build --target runtime --progress=plain .
~~~

Buildx with BuildKit provides detailed build progress output. Use `--progress=plain` to inspect each step and see which stages ran or hit cache.

## 13. Checklist for naming and reusing stages

Before finalizing the Dockerfile, verify:

- Every stage has a unique, role-descriptive name.
- Stage references use names rather than numeric indices whenever possible.
- Stages sharing dependencies inherit from an appropriate stage.
- The `runtime` stage receives only required artifacts via `COPY --from`.
- Build tools, test tools, and source code do not leak into `runtime` unintentionally.
- The `test` target is invoked explicitly in CI; never assume building `runtime` runs tests automatically.
- Caching is optimized via `COPY` ordering and a well-scoped build context.
- `ARG`, `ENV`, and platforms are declared in the appropriate stage scope.
- External images and named contexts have clear sources and traceable versions.
- The final image has been inspected and test-run on the target platform.

## 14. Conclusion

Stages in a Dockerfile split the build process into single-purpose environments. Naming with `AS` keeps references stable and readable. `FROM stage` lets a new stage inherit the filesystem and configuration of an existing stage; `COPY --from` selectively pulls artifacts from another stage or image. The `--target` option produces `test`, `build`, `runtime`, or `debug` images from a single Dockerfile.

Stage reusability reduces duplication and shares setup steps, while build caching avoids re-running steps with unchanged inputs. These two mechanisms complement each other but are not identical. With BuildKit, only stages in the selected target's dependency graph need to execute, so pipelines must explicitly invoke test targets to guarantee tests ran.

A well-crafted multi-stage Dockerfile has clear stage names, explicit dependencies, effective caching, and a runtime holding only necessary components. This structure speeds up builds, keeps release images lean, shrinks the attack surface, and makes CI/CD pipelines easier to govern.
