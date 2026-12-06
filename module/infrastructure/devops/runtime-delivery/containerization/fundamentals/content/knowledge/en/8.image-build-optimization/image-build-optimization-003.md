# Ordering COPY and RUN to Leverage Dependency Caching

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, the order of `COPY` and `RUN` instructions determines which parts of a Dockerfile can be reused when rebuilding an image. A well-ordered Dockerfile lets the builder retain time-consuming steps such as installing dependencies, while only rerunning the steps actually affected by source code changes.

This is a key skill in **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. When building and distributing images, development teams must understand image layers, build contexts, caching, and the inputs of each step. Caching shortens build times and reduces load on registries and package repositories, but it is only reliable when the process declares dependencies explicitly rather than relying on arbitrary external state.

## 1. How Docker Build Cache Works by Dependency Chain

A Dockerfile is processed sequentially. Each instruction creates a build step; steps that modify the filesystem can create a new layer. The builder stores the result and can reuse it in a subsequent build if the step's inputs still match the cache.

Example:

~~~dockerfile
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
~~~

You can visualize the dependency chain as:

~~~text
Base image
    |
    v
WORKDIR
    |
    v
COPY package.json + package-lock.json
    |
    v
RUN npm ci
    |
    v
COPY source code
    |
    v
RUN npm run build
~~~

If only source files change, the builder can reuse the steps prior to copying source, including `RUN npm ci`. The step copying source and the steps after it need to be re-evaluated.

Conversely, if the Dockerfile copies all source code before installing dependencies, any change in the build context can cause the `COPY` step to miss the cache. Subsequent `RUN` steps then also lose their chance to reuse the cache, even when the lockfile and dependencies have not actually changed.

### 1.1. What Does the Cache Key Depend On?

The builder must determine whether a step can reuse an older result. Factors that typically affect this include:

- The contents and relevant metadata of files brought in via `COPY` or `ADD`.
- The Dockerfile instruction and its arguments.
- The results of prior steps, because the current step depends on the filesystem state produced by previous steps.
- Build argument values used in a step.
- The base image and declared inputs of the build step.

For `COPY`, the builder checks the checksum of file contents and certain metadata to decide if cache can be reused. File modification time (`mtime`) is not included in the `COPY` cache checksum. Therefore, merely touching a file's timestamp without changing its contents typically does not cause a `COPY` cache miss.

For `RUN`, the builder does not re-execute the command to check whether a package repository, external URL, or network service has changed. Caching is determined from the instruction and known input state. If the `RUN` command has not changed and prior steps remain cached, the builder can reuse the old result even if external state is now different.

When a step cannot use the cache, subsequent steps usually must run again because their inputs may have changed. Thus, the placement of a broad `COPY` directly affects how many steps get rebuilt.

### 1.2. Cache Does Not Automatically Understand Application Logic

The builder does not know that a JavaScript file only affects the frontend, or that a `README` file does not affect dependencies. It relies on the inputs declared for the build step.

If you `COPY` the entire repository in one step, changing a `README`, test fixture, or documentation file can cause that step to miss the cache. If the dependency installation step sits after that `COPY`, the entire dependency installation may have to run again.

The Dockerfile author's job is to align each step's inputs as closely as possible with its actual dependencies: dependency manifests go into the dependency install step; source code goes into the compile or packaging step; documentation and unneeded files are excluded from the build context.

## 2. Why Copy Dependency Manifests First?

Downloading and installing dependencies typically takes much longer than copying a few manifest files. Dependencies usually only change when a package manifest, lockfile, build configuration file, or package source changes.

Therefore, an effective pattern is:

1. Copy dependency declaration files.
2. Run the command to install or download dependencies.
3. Copy source code.
4. Run the build or package the application.

This ordering creates a clear cache boundary. When source changes while the manifest and lockfile remain unchanged, the builder can reuse the dependency installation step.

Example with Node.js:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

Suppose the project has `package.json` and `package-lock.json`:

- If these two files do not change, copying the manifests can reuse the cache.
- When that `COPY` step is reused, `RUN npm ci` can also reuse the cache.
- When source code changes, copying source misses the cache and `RUN npm run build` reruns.
- If the lockfile changes, copying the manifests misses the cache, causing `npm ci` and subsequent steps to execute again.

This matches the real-world relationship: source code may change frequently, whereas dependencies only need reinstalling when dependency declarations change.

### 2.1. Why Use npm ci?

`npm ci` installs dependencies according to the lockfile and is suited for automated builds. It ensures the build uses the locked dependency set rather than resolving new versions based on version ranges in the manifest.

If you only copy `package.json` and omit `package-lock.json`, the cache and installation result may not fully reflect the locked dependencies. Include all files that affect dependency resolution in the `COPY` step before the install command—for example, `package-lock.json`, `.npmrc` if it holds required settings, and relevant workspace manifests.

Do not put registry secrets into the image. If a token is needed to fetch private packages, use a BuildKit secret mount in the dependency installation step rather than placing the token in `ENV`, `ARG`, or a file copied into a layer.

## 3. How Improper COPY and RUN Ordering Breaks Caching

Consider the following Dockerfile:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY . .
RUN npm ci
RUN npm run build

CMD ["npm", "start"]
~~~

Here, copying the entire source copies source code, documentation, test files, and everything else in the build context into the image. When any file within the `COPY` scope changes, the `COPY` step can miss the cache. All following steps such as `RUN npm ci` and `RUN npm run build` must be re-evaluated and usually must run again.

If a developer edits a single line in `src/server.js`, downloading and installing dependencies may still be repeated. Build time increases even though the lockfile did not change.

Reordered:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

Now source changes only affect steps after the source `COPY`. The dependency installation step sits before the change point and can reuse the cache.

| Input Change | Dockerfile Copying All Source First | Dockerfile Copying Manifests First |
|---|---|---|
| Edit source file | May rerun `npm ci` and build | Keeps `npm ci` cache, reruns source/build portion |
| Edit README in context | May cause dependency install to rerun | Does not affect dependency install step |
| Edit package-lock.json | Dependency install reruns | Dependency install reruns |
| Edit Dockerfile before install step | Steps after the edit point are re-evaluated | Steps after the edit point are re-evaluated |
| Edit file excluded from context via .dockerignore | Does not affect `COPY` | Does not affect `COPY` |

A cache hit is not guaranteed solely by reordering `COPY`. The step's inputs must actually remain identical, the cache must still be available, and the builder must support using the corresponding cache.

## 4. Selecting the Right Files to COPY Before RUN

Not every project has only a single manifest file. Identify all files that affect dependency installation or environment preparation.

### 4.1. Node.js and npm

A simple npm project typically needs:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
~~~

If the project uses `.npmrc` to configure registries, workspaces, or installation options, include that file in the dependency step if its contents affect the outcome. For npm workspaces monorepos, copy the workspace package manifests before running install.

General example:

~~~dockerfile
COPY package.json package-lock.json ./
COPY packages/api/package.json packages/api/package.json
COPY packages/shared/package.json packages/shared/package.json
RUN npm ci
COPY . .
RUN npm run build
~~~

The paths and number of manifests depend on the repository layout. If a workspace changes dependencies, its corresponding manifest must be included in the install step's inputs.

### 4.2. Java with Maven

With Maven, dependencies are primarily determined by `pom.xml`, parent POMs, module POMs, and related configurations. Illustrative Dockerfile:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /workspace

COPY pom.xml ./
RUN mvn -B dependency:go-offline

COPY src ./src
RUN mvn -B package -DskipTests
~~~

This is an example for a single-module Maven project with a simple structure. For multi-module builds, copy the parent POM and relevant child POMs before downloading dependencies. If using the Maven Wrapper, `mvnw`, the `.mvn` directory, and wrapper configuration are also required inputs.

`dependency:go-offline` attempts to pre-download required dependencies and plugins, but not every plugin or custom profile is fully resolved in all projects. The `package` step may still need to fetch additional artifacts if the build configuration uses components not yet downloaded.

For projects with tests, do not skip all tests by default merely to speed up the build. You can separate building and testing according to pipeline goals, but ensure mandatory tests still run in a controlled step.

### 4.3. Java with Gradle

With Gradle, files that commonly affect dependency resolution include:

- `settings.gradle` or `settings.gradle.kts`.
- `build.gradle` or `build.gradle.kts`.
- `gradle.properties`.
- `gradle/libs.versions.toml` if using a version catalog.
- Dependency lockfiles and plugin configurations.
- Gradle Wrapper in `gradlew` and `gradle/wrapper`.

Simple example:

~~~dockerfile
FROM gradle:8.10-jdk21 AS build

WORKDIR /workspace

COPY gradlew ./
COPY gradle ./gradle
COPY settings.gradle.kts build.gradle.kts gradle.properties ./
RUN ./gradlew dependencies --no-daemon

COPY src ./src
RUN ./gradlew build --no-daemon
~~~

File names and sets must be adjusted to fit the project. If the project uses Groovy DSL, replace `.kts` files with their corresponding `.gradle` files. For multi-project builds, copy module build files and required configuration files before resolving dependencies.

The `dependencies` task helps warm the cache in some projects, though it does not guarantee that every dependency and plugin for all tasks has been downloaded. Test with an actual build to see which tasks can use the cache and whether extra preparation steps are needed.

### 4.4. Python

With Python, `requirements.txt`, `pyproject.toml`, lockfiles, or dependency manager configuration files are suitable inputs to `COPY` first:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "-m", "my_service"]
~~~

If the project uses Poetry, uv, or another tool, copy the corresponding lockfile and configuration files before the install command. For example, with uv, the file set may include `pyproject.toml` and `uv.lock`; the install command must be configured to use the right lockfile.

Do not copy the entire source before installing dependencies if source code changes frequently and does not affect dependency resolution.

## 5. Splitting RUN Steps to Control Cache and Layers

The order of `RUN` instructions also affects caching. When a `RUN` step or its inputs change, subsequent steps may need to rerun. Therefore, place stable steps before frequently changing steps.

Example:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
RUN ./build.sh
~~~

System packages are installed before copying source code. When source changes, the package installation step can reuse the cache.

However, do not split `apt-get update` and `apt-get install` into two independent `RUN` instructions:

~~~dockerfile
RUN apt-get update
RUN apt-get install -y curl
~~~

If the update step hits the cache, an outdated package index may continue to be used in later builds. Combining update and install into the same `RUN` keeps them as a single cache unit:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
~~~

When this `RUN` step gets a cache hit, the builder can still reuse the old layer even if the remote package repository has been updated. If you need updated packages, you must explicitly refresh the cache or use pinned/snapshot package sources per build policy. The cache does not automatically check remote repository state.

### 5.1. Placing Frequently Changing Steps Later

A Dockerfile can be organized by stability level:

~~~text
Changes infrequently
  |
  +-- FROM: selected base image
  +-- Install system packages
  +-- COPY dependency manifests
  +-- RUN install dependencies
  |
  +-- COPY source code
  +-- RUN compile/build
  +-- COPY artifacts or release configuration
  |
Changes frequently
~~~

This is a general ordering principle, not a mandatory sequence for every project. Some applications need a build config file or script before installing dependencies; in that case, copy only the exact needed file early rather than copying the entire repository for convenience.

### 5.2. Do Not Over-Split RUN Just to Look Optimized

Each build step can create an extra layer or cache record. Splitting `RUN` helps reuse independent steps, but can also add layers to the image and increase complexity.

For commands that belong together—such as `apt-get update`, `apt-get install`, and cleaning up package indexes—combine them in the same `RUN` to avoid stale cached indexes and reduce leftover data in layers. For independent groups of tasks, split them for easier caching and maintenance.

The goal is to define cache boundaries by dependency relationships, not to maximize or minimize the number of `RUN` instructions at all costs.

## 6. Build Context and .dockerignore

Even with a well-ordered Dockerfile, an overly broad build context can still cause frequent cache invalidation. The build context is the set of files accessible to the builder during the build. When using:

~~~bash
docker build -t catalog-api .
~~~

the dot denotes the current directory as the build context.

If the context includes `.git`, `node_modules`, old build folders, logs, environment files, and unneeded documentation, they can make a broad `COPY` sensitive to many unrelated changes and send unnecessary data to the builder.

Use `.dockerignore` to exclude:

~~~text
.git
.gitignore
node_modules
dist
build
target
coverage
*.log
.env
.env.*
!.env.example
.DS_Store
~~~

Tailor the list to your tech stack and project needs. For example, if the Dockerfile needs to `COPY` a file inside `build`, do not exclude that directory from the context. If `.env.example` only holds non-secret sample configuration, it can stay; real `.env` files generally need to be excluded.

### 6.1. Scoped COPY

Instead of:

~~~dockerfile
COPY . .
~~~

you can copy specific directories and files:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci

COPY src ./src
COPY public ./public
COPY tsconfig.json ./
RUN npm run build
~~~

This ensures each step only depends on the files it needs. However, the Dockerfile must be updated when the project adds new input files. If the build script needs `vite.config.js`, `tsconfig.json`, or other files, include them in the context and `COPY` them to the right location before the build step.

One option is to use multiple scoped `COPY` instructions: `COPY` manifests before dependency installation, then `COPY` source and build configs before compiling.

## 7. Cases That Invalidate Cache

The following changes typically cause a cache miss:

- Modifying the contents of files used in `COPY` or `ADD`.
- Changing a `RUN` command or its arguments.
- Changing the base image or its digest.
- Changing a build argument used in the relevant step.
- Changing configuration files or manifests included in the step's inputs.
- Changing an earlier step, making the input state for later steps no longer identical.

The following changes usually do not invalidate a `COPY` step's cache if they do not affect file checksums:

- Changing only a file's `mtime`.
- Changing a file excluded from the build context by `.dockerignore`.
- Changing source files outside the `COPY` scope of that step.

Do not assume every change in a repository invalidates the build cache. The scope of the build context and each `COPY` determines which files affect the corresponding step.

### 7.1. Build Arguments and Cache

`ARG` can be used to pass values into the build:

~~~dockerfile
ARG APP_VERSION
RUN echo "Building version $APP_VERSION"
~~~

When the `ARG` value used in a `RUN` step changes, the cache for that step and subsequent steps can be invalidated. Only use a build argument in steps that actually need that value.

If you declare an `ARG` solely to attach metadata at the end of the Dockerfile, do not place it before the dependency installation step if its value does not affect dependencies. That prevents version metadata changes from rerunning dependency downloads.

Do not use `ARG` or `ENV` to pass secrets into a build. Values can appear in metadata or get stored in layers depending on usage. Use BuildKit secret mounts instead.

### 7.2. Base Image Changes

When `FROM` points to a mutable tag—for instance, the base image tag is updated—the builder may continue using a cached local image depending on the build command and pull handling. Use `--pull` to request checking and fetching a newer base image from the registry when needed:

~~~bash
docker build --pull -t catalog-api .
~~~

When you want to rebuild without using cache:

~~~bash
docker build --no-cache -t catalog-api .
~~~

These two options serve different purposes: `--pull` checks the base image against the registry, while `--no-cache` skips cache for build steps. They can be combined when you need to rebuild from a fresh base image and rerun every step.

For release images needing stability, pinning the base image by digest locks the input content. When intentionally updating the base image, update the digest in a reviewed change and rebuild.

## 8. BuildKit Cache Mounts for Package Managers

A layer's build cache and a package download cache are two different kinds of cache. If a `RUN` step is forced to rerun, the package manager might have to re-download data even if Docker cached the layer in a previous build.

BuildKit supports cache mounts to preserve a tool's cache directory across builds. Example with npm:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

`type=cache` attaches a builder-managed cache directory inside the `RUN` step. npm's downloaded data can be reused when the dependency installation step has to rerun. The cache mount directory is not packaged into the final image.

Key notes:

- Cache mounts reduce download traffic; they do not replace layer caching.
- If the lockfile has not changed and the `RUN` step hits the cache, the entire dependency installation step can be skipped.
- If the lockfile changes, `RUN` reruns but can reuse package archives in the cache mount.
- Cache mounts belong to the builder and can be pruned by cleanup policies; the build must still succeed when the cache is empty.
- If building as a non-root user, choose an appropriate target and permissions.
- Do not store long-lived credentials in cache mounts if the cache may be shared across different builds or users.

For pip, Maven, or Gradle, choose the corresponding cache directory. Paths and permissions must match the image user and the package manager's configuration.

## 9. Combining Cache with Multi-Stage Builds

Multi-stage builds split the process into multiple stages. Each stage can have its own `COPY` and `RUN` steps, so dependency caching principles apply within each stage.

Example with Node.js:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY . .
RUN npm run build

FROM nginx:stable
COPY --from=build /app/dist /usr/share/nginx/html
~~~

In the `build` stage:

- Manifests are copied first.
- Dependencies are installed when manifests change.
- Source code is copied after dependencies.
- The build command reruns when source or build inputs change.

In the `runtime` stage, only the built artifacts are copied from the previous stage. The final image does not need Node.js, the npm cache, or all source files if the application only serves static assets.

If source changes, the `build` stage may need to rerun from the source `COPY` step, but the dependency installation steps can still be reused. The `runtime` stage needs to update the artifacts copied from the `build` stage.

Multi-stage builds do not automatically make caching efficient. If `COPY` source is placed before dependency installation inside the `build` stage, the cache problem still remains.

## 10. Observing Caching During Builds

To understand which steps are reused, read the Docker build output.

~~~bash
docker build -t catalog-api .
~~~

With the classic builder or matching output, you may see `CACHED` or a cache-usage notice for a step. With BuildKit, the output typically displays each step and its cache status in progress format.

You can select a clearer output format:

~~~bash
docker build --progress=plain -t catalog-api .
~~~

When testing caching, test these scenarios:

1. Build the first time to populate the cache.
2. Rebuild with no file changes to observe cache hits.
3. Modify only a source file to see which steps rerun.
4. Modify only the lockfile to verify the dependency install step reruns.
5. Modify a file excluded by `.dockerignore` to confirm it does not affect the build context.
6. Use `--no-cache` to compare the process when layer caching is disabled.

Do not use `--no-cache` on every build. It is useful for testing or intentionally refreshing build steps, but it forfeits caching benefits and increases build time and load on package repositories.

### 10.1. Build Cache from Registry or CI

In CI environments, fresh builders may not have local caches. You can export and import caches via a registry or a cache backend supported by BuildKit.

General example with Buildx:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache,mode=max \
  -t registry.example.com/team/catalog-api:1.2.0 \
  --push .
~~~

The registry, access permissions, and builder must be configured appropriately. `mode=max` can export cache for intermediate stages, which is useful for multi-stage builds but can also produce larger caches. Policies are needed for cache tag management, write permissions, and cleanup.

Registry cache is a performance optimization input. Released images still need to be tested, scanned, and identified by digest like any other artifact.

## 11. Common COPY and RUN Ordering Mistakes

**Copying all source before installing dependencies.** Any source change can cause package installation to rerun. Copy manifests and lockfiles first.

**Missing a manifest or lockfile.** The builder may cache with the wrong scope, or dependency installation may not reflect all inputs. Identify every file affecting dependency resolution.

**Copying build configuration too late.** If an install or compile command needs a config file not yet in the image, the build will fail or require reordering. Place the exact required file in the appropriate step.

**Splitting `apt-get update` and `apt-get install` into two `RUN` steps.** An old update step can be reused from cache. Combine update, install, and package index cleanup in the same `RUN`.

**Putting secrets in `COPY`, `ARG`, or `ENV`.** Secrets can be stored in the image or metadata. Use BuildKit secret mounts and a runtime secret manager.

**Not using `.dockerignore`.** A large build context increases data sent to the builder and causes broad `COPY` steps to miss cache easily. Exclude unneeded files from the context.

**Treating cache mounts as a mandatory data source.** Cache mounts can be pruned. The build must still install dependencies successfully even when the cache mount is empty.

**Assuming `RUN` always reruns when package repositories change.** The builder does not check Internet state to decide `RUN` cache. Actively refresh the cache or use managed package sources.

**Placing a frequently changing step too early.** If a volatile `ARG` or `COPY` sits before dependency installation, every subsequent step can lose cache. Place stable inputs earlier and volatile inputs later.

## 12. Workflow for Designing COPY and RUN Order

When writing or optimizing a Dockerfile, follow this sequence:

1. Identify the inputs of each step: base image, package manifests, lockfiles, source, build configuration, and artifacts.
2. Group files by dependency relationships. Files needed for dependency resolution must enter before the dependency installation command.
3. Place stable steps such as system package and dependency installation before copying frequently changing source code.
4. Use scoped `COPY` or `.dockerignore` to exclude unnecessary files.
5. Combine commands requiring consistency—such as updating and installing system packages—in the same `RUN`.
6. Use cache mounts if the package manager downloads significant data and the install step must rerun often.
7. Place compile, test, or artifact build steps after the corresponding source and configuration have been copied.
8. With multi-stage builds, apply the same principles in each stage and copy only needed artifacts to the runtime stage.
9. Rebuild under different change scenarios and read the output to confirm which steps are cached.
10. Record base images, dependencies, and download sources so caching does not hide non-deterministic inputs.

A good Dockerfile does not just build fast on the second run. It must also work properly when the cache is cleared, when CI runs on a fresh builder, and when dependencies change intentionally.

## 13. Cache Optimization Checklist

- [ ] Base image is chosen and version-managed appropriately.
- [ ] Manifests and lockfiles are copied before dependency installation commands.
- [ ] Dependency installation depends only on the files actually needed.
- [ ] Source code is copied after dependencies are prepared.
- [ ] Required build configuration is copied before the compile step.
- [ ] `.dockerignore` excludes caches, outputs, environment files, and unnecessary data.
- [ ] Package update and install steps are grouped in the same `RUN` where appropriate.
- [ ] No secrets are placed in the image, build arguments, or build context.
- [ ] Cache mounts are used only as performance optimizations, not required data.
- [ ] Multi-stage builds preserve caching in build stages and transfer only needed artifacts.
- [ ] Tested rebuilding with no changes, source changes, and lockfile changes to observe caching.
- [ ] Build still succeeds with an empty cache or a fresh builder.

## 14. Conclusion

The order of `COPY` and `RUN` should reflect the stability and dependency relationships of inputs. Copying manifests and lockfiles first, installing dependencies, and then copying source code keeps the install step cached when only source code changes. Scoped `COPY`, `.dockerignore`, cache mounts, and multi-stage builds further improve build speed and image size.

Caching is a mechanism for reusing results based on inputs known to the builder. It does not automatically detect whether external package repositories or URLs have changed. Therefore, control dependency versions, proactively refresh caches when needed, and verify builds in both cache-hit and empty-cache states. When a Dockerfile accurately expresses dependencies, images are built faster while remaining controllable and reproducible across CI and deployment environments.
