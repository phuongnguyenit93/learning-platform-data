# Executing Build Commands with RUN and Layer Impact

In a Dockerfile, the **RUN** instruction executes commands during image building. The resulting filesystem changes from the command are recorded in an image layer, so how RUN commands are structured directly affects image size, cache reusability, build time, and maintainability. A command that installs packages, compiles source code, or generates files leaves data in its layer; if that data is deleted in a subsequent RUN, the bytes from the earlier layer can still remain inside the image.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Understanding RUN and layers properly helps create compact, repeatable, and easy-to-update images.

## 1. RUN executes at the build stage

A Dockerfile specifies the steps to build an image. Docker build reads instructions in order, prepares the filesystem from the base image, and executes the necessary build steps. RUN is the instruction used to run commands in that build environment, for example:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
CMD ["python", "src/main.py"]
~~~

In this example, RUN installs dependencies while building the image. When a container starts, Docker executes CMD to launch the application. RUN is not the command that starts the application every time a container is created.

### 1.1. Distinguishing RUN, CMD, and ENTRYPOINT

These three instructions are often confused because all three can specify commands:

| Instruction | Timing | Purpose |
|---|---|---|
| RUN | During image build | Performs build work and writes results into an image layer |
| CMD | When creating a container | Provides the default command or default arguments when running a container |
| ENTRYPOINT | When creating a container | Specifies the main program executed when running a container |

A Dockerfile can have many RUN instructions, but only one effective final CMD and one effective final ENTRYPOINT according to Dockerfile rules. RUN does not replace CMD or ENTRYPOINT. Do not place long-running service startup commands inside RUN because the build process must finish for the image to be created.

## 2. Shell form and exec form syntax

RUN has two main syntax forms.

### 2.1. Shell form

~~~dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends curl
~~~

Shell form executes via the image's default shell, typically `/bin/sh -c` on Linux. Through the shell, commands can use:

- Command chaining operators such as `&&` and `||`.
- Pipes such as `|`.
- Redirections such as `>` or `2>`.
- Environment variables and parameter expansion.
- Control structures such as `if`, `for`, and command substitution.

Example:

~~~dockerfile
RUN export APP_BUILD_MODE=release && mkdir -p /opt/app && printf '%s\n' "$APP_BUILD_MODE" > /opt/app/build-mode
~~~

Commands chained with `&&` proceed only if the preceding command succeeds. This is helpful when steps depend on each other and the build should fail immediately if one step errors.

### 2.2. Exec form

~~~dockerfile
RUN ["python", "-m", "compileall", "/app"]
~~~

Exec form declares the executable and each argument as a JSON array. Docker invokes the program directly without automatically running it through a shell. Consequently, shell operators such as `&&`, pipes, or environment variables are not interpreted unless a shell is explicitly invoked.

Example invoking a shell to chain multiple commands:

~~~dockerfile
RUN ["/bin/sh", "-c", "mkdir -p /opt/app && echo ready > /opt/app/status"]
~~~

Exec form is useful when specifying the executable and arguments explicitly without depending on a default shell. If shell syntax is needed, choose shell form or explicitly invoke a shell in exec form. Distroless images may not contain a shell, so RUN commands must be designed appropriately for the build environment and stage being used.

## 3. Each RUN can create a filesystem layer

In the traditional image layer model, filesystem changes from each RUN instruction are packaged into a new layer stacked above prior layers. Layers are typically archive-style diffs; the image manifest references an ordered list of layers. Layer content is identified by digest.

Example:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
~~~

Three RUN instructions represent three separate build steps. The first RUN may write package index metadata into the first layer. The second RUN adds packages and installation data into the second layer. The third RUN deletes the index files in a new layer. When the filesystem is merged, deleted files no longer appear in the final view, yet their bytes can still reside in the earlier layer.

This is why an image can be large even when the final visible filesystem contains few files. Deleting a file in a newer layer creates a whiteout or corresponding change that hides the file from a lower layer; it does not rewrite previously committed layer blobs.

### 3.1. Combining dependent operations into the same RUN

You can install packages and delete the package lists within a single RUN:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
~~~

The package list files are created and then removed in the same step. The final state of the RUN step does not contain those files, so they do not need to be persisted in this step's image layer. This is a common technique to reduce image size on Debian/Ubuntu-based images.

Avoid splitting this into:

~~~dockerfile
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
~~~

In this structure, deletion only affects the newest layer; data already saved in the previous layer still belongs to the image. Grouping closely related operations helps control the resulting filesystem and avoids storing unnecessary temporary files.

### 3.2. Do not combine everything into one giant RUN

Combining commands reduces layer count and removes temporary files in the same step, but an overly long RUN makes the Dockerfile hard to read, hard to diagnose, and poor at reusing cache. Group tightly coupled operations—such as updating the package index, installing packages, and cleaning the package index. Keep independent steps or steps with different change lifecycles as separate instructions when doing so improves maintainability.

The goal is organizing layers by logical change groups, not minimizing the number of RUN instructions at all costs. Clear layers help readers understand how the image was constructed and support caching when only a subset of inputs changes.

## 4. How RUN affects build cache

Docker can store build step results and reuse them on subsequent builds. When a step can use cache, the builder skips re-executing the command if the cache key and input state match.

Example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

If only files inside `src` change, the dependency `COPY` and `RUN npm ci` steps can be reused from cache because their inputs did not change. If `package.json` or `package-lock.json` changes, the cache for the `COPY` step and subsequent steps can be invalidated, causing `npm ci` to run again.

### 4.1. Instruction ordering and cache scope

Instructions preceding a RUN step establish the input state for that step. When inputs change, the cache for the current step and later steps may no longer be valid. Therefore:

- Place infrequently changing steps before frequently changing steps.
- Copy lockfiles and dependency manifests before source code.
- Install dependencies only after dependency declaration files are in the build context/stage.
- Place application compilation steps after installing required tools and dependencies.

This ordering allows the builder to reuse time-consuming steps when changes only affect source code.

### 4.2. Cache does not automatically detect every external Internet change

A command like `RUN apt-get update` can be reused from cache if the step's cache key has not changed. The builder does not necessarily contact remote package repositories to check if repository contents changed. Thus, a Dockerfile may continue using stale cached results even after package repositories are updated.

To manage reproducible dependencies and intentional updates:

- Use lockfiles or pin package versions where appropriate.
- Combine package index updates and package installations in the same RUN.
- Proactively refresh cache when checking for new updates.
- Record base images and dependencies used in each release.

Build options have distinct scopes:

~~~bash
docker build --no-cache -t example/app:dev .
docker build --pull -t example/app:dev .
~~~

The `--no-cache` option forces build steps to re-execute instead of using cache; `--pull` instructs the builder to check for and pull a newer base image for the specified reference. These two options are different and can be combined when an update workflow requires both.

## 5. BuildKit RUN mounts: using temporary data without committing to image layers

BuildKit extends RUN with mount options. These mounts are attached while a RUN step executes; mount contents are not automatically committed into the image layer. This is a practical way to use package caches, secrets, SSH agents, source bind mounts, or temporary filesystems.

To use newer Dockerfile syntax, declare the frontend:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

Specific capabilities depend on the Dockerfile frontend and builder version in use. If building with an older builder that lacks support for the syntax, the RUN step may fail.

### 5.1. Cache mounts

A cache mount preserves cache data across builds without including the cache contents in the image layer:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY src/ ./src/
CMD ["python", "src/main.py"]
~~~

In this example, `pip` can reuse previously downloaded packages from the cache across builds. Packages installed into the image's Python environment are still written into the layer; the cache contents at `/root/.cache/pip` are managed separately by the builder and are not packaged into the final image.

Cache mounts are performance optimizations, not a single source of truth. Builds must still succeed when the cache is empty or pruned. Never store artifacts needed by the application to run solely inside a cache mount.

For package managers that require locking cache access during updates, configure the appropriate sharing attribute. For example, BuildKit supports `sharing=locked` to serialize cache access across concurrent builds when a tool requires it.

### 5.2. Secret mounts

Do not pass passwords or tokens via ARG, ENV, or `echo` inside RUN. Values may be recorded in metadata, history, logs, or layers. BuildKit supports secret mounts to supply temporary secrets to a single step:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf pip install -r requirements.txt
~~~

A build can pass the secret from a local file:

~~~bash
docker build --secret id=pip_conf,src=./pip.conf -t example/private-app:dev .
~~~

The secret is mounted only during that RUN step and is not automatically saved into the image layer. However, a build command can still leak a secret if it explicitly copies it into the target filesystem, prints it to logs, or writes it into an artifact. Protect source files and build log access permissions.

### 5.3. SSH mounts

When a build needs access to a private Git repository over SSH, you can forward an SSH agent into a RUN step instead of copying a private key into the image:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh git clone git@example.com:team/private-source.git /src
~~~

Build with the forwarded SSH agent:

~~~bash
docker build --ssh default -t example/private-source:build .
~~~

An SSH mount provides the agent while the RUN step executes. Do not write private keys to layers or leave credentials in build directories. Verify host keys and repository access policies just as in a standard build environment.

### 5.4. Bind mounts and tmpfs mounts

BuildKit also supports bind mounts so a RUN step can read data from the build context or another stage without needing to COPY all of that data into an image layer. Example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24 AS build
WORKDIR /src
RUN --mount=type=bind,source=.,target=/src mkdir -p /out && go build -o /out/server ./cmd/server
~~~

In this example, the source is mounted for the build command to read; the artifact written to `/out` lies outside the mount so it can be retained in the build step's output. RUN bind mounts are read-only by default unless write access is enabled. Identify clearly which files are written to the stage filesystem and which exist only inside the mount.

A tmpfs mount creates a temporary filesystem during RUN execution:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=tmpfs,target=/tmp mkdir -p /opt/app && generate-temporary-data --output /opt/app/generated
~~~

Data inside `/tmp` is discarded when the RUN step finishes. Files written to `/opt/app/generated` outside the mount can be committed to the layer. Tmpfs fits temporary data that should disappear after the build step; do not use it for artifacts needed in later stages unless those artifacts are written out to the stage filesystem.

### 5.5. Comparing mount types

| Mount type | Purpose | Automatically saved to image layer? |
|---|---|---|
| cache | Reuse cache data across builds | Mount content is not committed to the layer |
| secret | Provide temporary credentials to a single RUN | Secret is not committed automatically |
| ssh | Provide SSH agent to a build step | Agent is not committed to the layer |
| bind | Read source data or another stage during RUN | Mount is not committed; files written outside the mount can be saved |
| tmpfs | Store temporary data in memory for a RUN step | tmpfs content is not committed |

The common principle is that mounts supply data to a command without committing the mount contents themselves into the layer. Any files created by the command elsewhere in the stage filesystem can still become part of the layer.

## 6. RUN and package management to prevent layer bloat

A common mistake is installing packages in one RUN and cleaning caches in subsequent RUNs:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
~~~

Temporary files may already have been saved in earlier layers before cleanup commands run. The merged filesystem no longer shows those files, yet the image still carries their bytes in older layers.

Better organization:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
~~~

With Alpine:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl ca-certificates
~~~

Depending on the package manager, `--no-cache` flags or cache cleanup methods differ. Use the proper mechanism for the base image. Installing packages and cleaning indices and caches in the same RUN ensures the resulting layer does not retain unnecessary temporary data.

### 6.1. Version pinning and update control

A small image is not automatically a reproducible image. If a package manager always installs the latest version from repositories, the same Dockerfile can yield different results at different times. To control this:

- Pin critical package versions or use repository snapshots when required by workflow.
- Lock application dependencies with lockfiles.
- Update deliberately and rebuild images when patches are released.
- Record base image and resulting image digests.
- Scan built images—not just Dockerfiles—for vulnerabilities.

Do not pin versions to the point of ignoring security updates. Maintain a regular process to evaluate, update, and release new versions.

## 7. RUN in multi-stage builds

Multi-stage builds allow executing multiple RUN steps in a build stage and then transferring only required artifacts to a runtime stage. Compilers, package managers, and build-time dependencies can be left out of the final image.

Go application example:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

`RUN go mod download` and `RUN go build` produce outputs inside the build stage. The final stage receives only the `/out/server` binary. Compiler packages, source code, and caches are not copied into the runtime image unless explicitly instructed.

The build cache of the build stage can still be retained by the builder to speed up future builds. That does not mean the cache becomes part of the runtime image. When analyzing disk usage, separate the final image from builder cache data.

### 7.1. Building artifacts and cleaning temporary files in the same step

If a step generates temporary files strictly for compilation, those files can be removed in the same RUN after the artifact is created:

~~~dockerfile
RUN make build && install -D -m 0755 build/server /out/server && rm -rf build/tmp
~~~

Files remaining after RUN are recorded into the layer. If the runtime stage only needs `server`, a cleaner pattern is usually using a separate stage and copying only the required artifact to the final stage.

## 8. Measuring and observing the impact of RUN

Several commands help inspect an image after building:

~~~bash
docker build -t example/app:run-layer .
docker image ls example/app
docker image inspect example/app:run-layer
docker system df -v
~~~

Tools like `docker history` help inspect layer history per build command:

~~~bash
docker history example/app:run-layer
docker history --no-trunc example/app:run-layer
~~~

History output displays image build steps, reported layer sizes, and associated commands. Some steps may show `0 B` because they only modify metadata or create no significant filesystem diff. History is not a complete copy of the original Dockerfile and does not replace inspecting manifests/layers.

### 8.1. Experimenting with two Dockerfile styles

Create two test images from the same base image. The first installs packages and deletes cache in a separate RUN:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
~~~

The second installs packages and cleans package lists in the same RUN:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
~~~

Build both with different tags, then use `docker history` and `docker image ls` to compare. The second typically has a smaller installation layer because package list files are deleted before the layer is committed. Exact results depend on packages, repository versions, base image, and builder.

When comparing, use the same base image and equivalent build conditions. If one build hits package caches or pulls different package versions, size comparisons will no longer reflect RUN structure alone.

## 9. Common mistakes

**"Deleting files in a later RUN shrinks the image."** Files may be hidden from the final filesystem, but bytes in the earlier layer still exist. Create and clean temporary files in the same RUN or use appropriate mounts.

**"RUN is the command that starts the application."** RUN executes at build time. CMD and ENTRYPOINT specify commands when creating containers.

**"Every RUN must be merged into a single instruction."** Combining dependent operations reduces temporary data and extra layers; keeping independent steps separate improves readability and cache utilization.

**"RUN automatically re-runs whenever package repositories update."** Cache does not automatically check all external source changes. Refresh caches or design intentional dependency update workflows.

**"Shell operators still work in exec form."** Exec form invokes the executable directly. To use `&&`, pipes, or shell variables, invoke a shell explicitly.

**"Cache mounts are packaged into the image."** Cache mount contents are managed separately by the builder; files written by commands outside the mount can still end up in the layer.

**"Secret mounts guarantee secrets cannot leak."** Secrets are not committed automatically, but a build command can still print or copy secrets into layers or logs. Guard how they are used.

**"Build cache and image layers are the same storage."** Cache can contain intermediate results not present in the final image. Measure cache and images separately.

## 10. Workflow for designing RUN in Dockerfiles

When writing a Dockerfile, you can apply the following sequence:

1. Select a base image and version suited to the build or runtime environment.
2. Copy lockfiles and dependency declarations before source code for effective caching.
3. Use RUN to install needed tools and dependencies; combine installation with temporary file cleanup in the same step when appropriate.
4. Use cache mounts to reuse package caches without putting caches into the image.
5. Use secret or SSH mounts for build-time credentials; never write secrets into layers.
6. Use multi-stage builds to separate compilers and build tools from the runtime image.
7. Copy only required artifacts and application assets into the final stage.
8. Build, inspect history and image size; verify results under reproducible build conditions.
9. Update dependencies and base images per security workflow, then publish new images with recorded digests.

A well-organized Dockerfile gives every RUN a clear purpose, uses caching effectively, and prevents temporary data from entering the final image. Combining suitable shell or exec form, cache mounts, secret mounts, and multi-stage builds gives better control over both build times and release size.
