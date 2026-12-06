# The Role of BuildKit vs. the docker build Interface

When typing `docker build -t demo:1.0 .`, we are using a **command interface** to ask Docker to build an image. However, the command alone does not explain all the work behind the scenes: what parses the Dockerfile, what decides which steps can run in parallel, what manages the cache, and what exports the resulting image?

In the modern Docker ecosystem, three components must be distinguished:

- **`docker build`**: the user-facing command invoked through the Docker CLI, accepting the Dockerfile, build context, and options.
- **BuildKit**: the build execution engine (*build engine/backend*), which analyzes the operation graph, resolves dependencies, uses the cache, and produces the output.
- **Buildx**: a CLI plugin providing `docker buildx ...` commands to use BuildKit and manage multiple builders, drivers, caches, CPU/OS platforms, and output export methods.

This is the opening lesson of the **BuildKit and Buildx** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding the boundary between them helps answer real-world questions: why Dockerfile changes affect the cache, why `docker build` and `docker buildx build` may select different builders, why a build succeeds yet `docker images` does not show the image, and how to control secrets, resources, and CPU architectures when pushing images to a registry.

## 1. One Build Command, Multiple Layers of Responsibility

```mermaid
flowchart TB
    USER["Developer or CI/CD"]
    CLI["Docker CLI<br/>docker build"]
    BX["Buildx plugin<br/>docker buildx build / builder management"]
    DK["BuildKit backend<br/>buildkitd, solver, cache"]
    FRONT["Dockerfile frontend<br/>Dockerfile → LLB"]
    CTX["Build context<br/>source, .dockerignore, named context"]
    EXPORT["Exporter<br/>image / registry / local artifact"]
    OUT["Image store or registry<br/>or output file set"]
    USER --> CLI
    USER --> BX
    CLI --> DK
    BX --> DK
    CTX --> FRONT
    FRONT -->|"LLB graph"| DK
    DK --> EXPORT
    EXPORT --> OUT
```

The diagram illustrates **separation of roles**, not a fixed call sequence across every Docker version. In many modern Docker CLI versions, `docker build` also goes through Buildx/BuildKit integration; Buildx is not necessarily a process that always sits "between" the CLI and BuildKit in a single linear path.

| Component | Question it answers | Example |
| --- | --- | --- |
| Docker CLI / `docker build` | What is the user asking to build, from which context, and with what tag/options? | `docker build -t api:1.0 .` |
| Dockerfile frontend | What does the Dockerfile syntax mean, and how do build operations depend on each other? | `FROM`, `COPY`, `RUN`, `# syntax=...` |
| BuildKit solver | Which steps need to run, which come from cache, and which can run in parallel? | LLB graph, cache key, operation execution |
| Builder | A concrete BuildKit environment with a driver, workers, cache, and supported platforms | `default` builder, `docker-container` builder |
| Buildx | Selecting/managing builders and exposing advanced build options | `docker buildx ls`, `buildx create`, `buildx build` |
| Exporter | Where does the result go after the build completes? | `--load`, `--push`, `--output` |

**Key point:** *A Dockerfile is the input description, `docker build` is a request interface, BuildKit is the execution engine, and Buildx is the tool that orchestrates and extends access to that engine.*

## 2. docker build: A User Interface, Not the Entire Build Engine

Common syntax:

```bash
docker build -t hello:1.0 -f Dockerfile .
```

Here:

- `docker build` is the command passed to the Docker CLI.
- `-t hello:1.0` requests attaching a name/tag to the resulting image.
- `-f Dockerfile` selects the Dockerfile.
- The trailing `.` selects the **build context**. It is not `WORKDIR` inside the Dockerfile.
- The CLI communicates with the Docker/builder environment to fulfill the request; it does not turn itself into a build container and does not execute every Dockerfile instruction directly via a shell on the host.

A CLI interface also handles argument parsing, selecting the context/builder, authenticating when needed, and returning messages/errors. Dependency calculation, layer pulling, and execution of build steps belong to the backend that the CLI calls.

### 2.1. Why Running docker build Does Not Mean "Legacy Builder"?

Docker used to have a *legacy builder* before BuildKit. On modern Docker Engine/CLI versions for Linux containers, BuildKit is typically the default backend for `docker build`; Buildx is integrated or used according to the installed version's mechanism.

Therefore:

- Seeing the **`docker build`** command does not mean Docker is using the legacy builder.
- Seeing output steps such as `[internal] load build definition`, `resolve image config`, or `CACHED` usually indicates BuildKit-style output.
- Windows container builds, older Docker versions, or custom builder configurations may behave differently. One should not claim that every machine at every point in time uses the same backend.
- The `DOCKER_BUILDKIT` environment variable has been used to select BuildKit or the old build path in some environments, but it is not the only way to determine it, and legacy mechanisms may be restricted or removed depending on the version. Do not build new pipelines assuming the legacy builder will always be available.

To check in practice, use the public CLI commands and inspect builder information rather than guessing from the command name:

```bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect
```

`docker buildx version` is also how to check whether the machine has the Buildx plugin installed. If the command does not exist, check how Docker CLI/Buildx is installed in that environment instead of assuming Docker Engine is broken.

### 2.2. Where Does docker build Differ from docker buildx build?

In many modern Docker CLI releases, both can use BuildKit, but they differ in **control interface and builder selection**:

| Criterion | `docker build` | `docker buildx build` |
| --- | --- | --- |
| Primary purpose | Familiar build command, compatible with traditional workflows | Full Buildx interface for BuildKit |
| Common backend | BuildKit on modern Docker | BuildKit |
| Builder selection | Usually uses the default builder of the Docker context, unless specified via a flag/variable | Usually uses the builder selected by Buildx or specified via `--builder` |
| Builder management | Not a builder management command group | Has `buildx create`, `ls`, `use`, `inspect`, `rm` |
| Multi-platform, cache/export | Actual capabilities depend on CLI/backend/driver | Has explicit interface for `--platform`, `--cache-to`, `--cache-from`, `--output`, `--push`, `--load` |
| Post-build image result | Usually exported into the local image store with an appropriate default builder | Depends on driver and exporter; a custom builder may not automatically `--load` |

**Be careful:** selecting a builder with `docker buildx use` does not guarantee that every `docker build` invocation will immediately use that builder. According to Docker documentation, `docker build` typically prioritizes the default builder bound to the Docker Engine/context, unless overridden via `--builder` or a supported mechanism. When reproducible results are needed, specify the builder **explicitly**.

## 3. What Does BuildKit Do Behind the Dockerfile?

BuildKit is not just a faster log printer. It changes how build work is organized into an **operation graph with dependencies**, making execution, caching, and result export flexible.

### 3.1. Dockerfile Frontend and LLB

For a standard Dockerfile, the frontend reads the instructions and translates them into a low-level representation called **LLB (Low-Level Build)**. The BuildKit solver processes the LLB graph to know which operations depend on which.

```mermaid
flowchart LR
    DF["Dockerfile + build context"] --> FE["Dockerfile frontend"]
    FE --> LLB["LLB: operation graph"]
    LLB --> S["BuildKit solver"]
    S --> CACHE["Cache key / cache records"]
    S --> WORK["Execution worker"]
    WORK --> RESULT["Build result"]
    CACHE --> S
```

This enables several capabilities:

- **Dependency resolution**: a step executes only when its required inputs are ready.
- **Parallel execution**: truly independent parts of the graph can run concurrently, rather than forcing every step to execute strictly sequentially.
- **Skipping unnecessary stages**: if the build target only needs one branch, BuildKit can avoid executing unused branches.
- **Content/input-based operation caching**: matching results can be reused, not just by "matching Dockerfile line numbers."
- **External cache and output exchange**: caches can be imported/exported through supported backends, serving CI with ephemeral workers.

Not every Dockerfile builds faster in every case. If the only time-consuming step is a monolithic `RUN` command that cannot be split or must fetch fresh data, BuildKit does not magically make the application's own algorithm faster.

### 3.2. Dockerfile Frontend and the # syntax Directive

The top of a Dockerfile can include a parser directive:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
RUN echo "hello" > message.txt
CMD ["cat", "/app/message.txt"]
```

The `# syntax=...` line specifies the Dockerfile frontend used by BuildKit when the environment supports it. The frontend determines the syntax of build instructions, such as special `RUN --mount` forms; **it is not a command that installs BuildKit into the runtime image**.

Distinguish between:

- **Frontend**: understands Dockerfile syntax and constructs the operation representation.
- **BuildKit backend**: executes operations according to the graph, caches, and exports.
- **Runtime image**: the final artifact used by Docker Engine/containers; there is no reason for it to contain BuildKit just because the image was built with BuildKit.

In production projects, control the frontend syntax version according to your organization's stability policy and verify actual builder support.

### 3.3. How Do BuildKit and Layer Cache Differ?

A Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Placing dependency manifest files before source code ensures that when only `src/` changes, the builder can usually reuse the dependency installation result. However, caching also depends on **file contents, commands, environment/build arg configurations, platform, base image, and backend**.

Notes:

- `RUN` executes commands; `RUN` caching does not automatically know whether remote network resources have changed. A command fetching an external "latest" version can be masked by cache if Dockerfile inputs have not changed.
- Modifying `.dockerignore` or the build context can affect the input set of `COPY`.
- `--no-cache` instructs the builder to bypass build cache according to its capabilities, but does not necessarily force pulling new base images; fetching a fresh base image requires considering `--pull`.
- **Correctness of caching from a business/application perspective** is the responsibility of how build inputs are described, not just the engine.

### 3.4. Cache Mount vs. Layer Cache

BuildKit provides temporary mounts for `RUN` steps:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

A cache mount for `/root/.npm` helps reuse previously downloaded npm packages when the dependency installation command **must run again**. Cache mount contents are not included as a required part of the final image and should not be treated as durable storage for application data.

**Comparison:**

| Mechanism | Purpose | When does it take effect? |
| --- | --- | --- |
| Layer/instruction cache | Reuse previous build results when inputs are unchanged | The `RUN` step can be skipped completely |
| `RUN --mount=type=cache` | Reuse downloaded/compiled data across re-executions of a step | `RUN` re-runs, but package/library cache is still useful |
| External cache `--cache-to` / `--cache-from` | Pass necessary metadata/cache across builds or different runners | CI runs on a fresh machine or new builder with cache access |
| `.dockerignore` / selective copy | Reduce unnecessary inputs and unintended cache invalidation | Before the builder processes context/`COPY` |

These mechanisms complement rather than replace one another.

## 4. How Does Buildx Manage Builders?

A **builder** is a BuildKit environment known to Buildx. It has a **driver** that determines where BuildKit runs, how it is managed, and where it supports exporting/storing results.

Inspection commands before making any changes:

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

For example, a builder named `default` often appears and is tied to the current Docker Engine. However, a learner's machine may have multiple Docker contexts, pre-existing builders, or a backend managed by Docker Desktop; do not draw conclusions based on a fixed name alone.

### 4.1. Some Common Drivers

| Driver | Where does BuildKit run? | Common scenario | Key point to remember |
| --- | --- | --- | --- |
| `docker` | BuildKit integrated with Docker Engine | Default local builds on many machines | Convenient for building and placing results directly in the local image store |
| `docker-container` | BuildKit daemon running in a Buildx-managed container | Dedicated builder, flexible caching and multi-platform | Built images may **not automatically appear in the local Docker image store** |
| `remote` | Connects to a separately deployed BuildKit daemon | Centralized builder / another build host | Requires configuring endpoint address, authentication, and backend permissions |
| `kubernetes` | BuildKit workers managed via Kubernetes when plugin/cluster supports it | Distributed CI/builds across a cluster | Requires appropriate RBAC, resource policies, and backend security |

Drivers have different capabilities and limitations regarding platforms, cache exporters, outputs, and worker types. **Not every option is available identically across all drivers and Docker Engine versions.**

### 4.2. Creating a Builder Using docker-container

On a machine where creating a new builder is permitted:

```bash
docker buildx create \
  --name learn-buildkit \
  --driver docker-container \
  --use

docker buildx inspect --bootstrap
docker buildx ls
```

Explanation:

- `create`: registers a builder named `learn-buildkit`.
- `--driver docker-container`: requests a BuildKit backend running inside a container.
- `--use`: selects that builder for subsequent Buildx commands.
- `inspect --bootstrap`: initializes/checks the backend, which may create or start the BuildKit container; unlike a read-only metadata command.
- `ls`: inspects the list of builders, drivers, endpoints, and status.

In rootless environments, Docker Desktop, or permission-restricted CI, bootstrapping may require specific configuration or privileges. Do not create builders on a shared multi-user production host without appropriate administrative authorization.

### 4.3. Selected Builder Affects Cache and Output

When switching builders, you may observe:

- Cache present in builder A is **not automatically available** in builder B.
- Supported platform lists vary depending on the worker.
- A build succeeds, yet **no image appears in `docker image ls`** if the builder did not export it in the expected way.
- `docker build` and `docker buildx build` may select different backends due to builder selection rules.

To avoid ambiguity in CI, specify the builder explicitly:

```bash
docker buildx build \
  --builder learn-buildkit \
  --load \
  -t learn-buildkit-demo:1.0 \
  .
```

The `--load` flag is suitable for a **single-platform** image result intended to run/test on the local machine. For multi-platform builds and certain image stores, `--push` or another exporter is more appropriate (detailed later).

## 5. Hands-On Practice: One Dockerfile, Two Build Interfaces

Goal: build a small Go application, observe BuildKit, then build with a dedicated builder and see the purpose of `--load`. The example uses Linux containers; it requires Docker Engine/Buildx, build permissions, and the ability to pull base images if not already cached.

### 5.1. Preparing the Project

```text
buildkit-lab/
├── Dockerfile
├── go.mod
└── main.go
```

Contents of `go.mod`:

```text
module example.com/buildkit-lab

go 1.24
```

Contents of `main.go`:

```go
package main

import "fmt"

func main() {
    fmt.Println("hello from a BuildKit build")
}
```

Contents of `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux go build -o /out/demo .

FROM alpine:3.21 AS runtime
COPY --from=build /out/demo /usr/local/bin/demo
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/demo"]
```

**Why is this example suitable?**

- `# syntax=docker/dockerfile:1` selects the Dockerfile frontend compatible with BuildKit features.
- The `build` stage has the Go toolchain; the `runtime` stage only receives the compiled binary.
- `RUN --mount=type=cache,target=/root/.cache/go-build` allows reusing Go compilation cache when possible.
- `CGO_ENABLED=0` avoids libc dependencies in this pure-Go example.
- `USER 65532:65532` runs the runtime container with a non-root UID/GID. The program only prints a message and does not need to write files.
- The `alpine:3.21` base image of the final stage is sufficient to execute the binary, and building the image with BuildKit **does not put BuildKit into the runtime image**.

### 5.2. Building with docker build

From inside the `buildkit-lab` directory:

```bash
docker build --progress=plain -t learn-buildkit-demo:docker .
docker image inspect -f '{{.Config.Entrypoint}}' learn-buildkit-demo:docker
docker run --rm learn-buildkit-demo:docker
```

Expected container output line:

```text
hello from a BuildKit build
```

`--progress=plain` requests plain-text build output, making it convenient to see which steps hit the cache. Depending on the CLI/backend version, log formatting may vary; if the flag is not supported, use `docker build -t ... .` and inspect the result.

Repeat the build:

```bash
docker build --progress=plain -t learn-buildkit-demo:docker .
```

You will normally see several steps marked as cache hits. This is **an indication that matching results can be reused**, not a guarantee that every step is cached on every machine.

### 5.3. Building with Buildx Using a Dedicated Builder

If you created `learn-buildkit` in section 4:

```bash
docker buildx build \
  --builder learn-buildkit \
  --progress=plain \
  --load \
  -t learn-buildkit-demo:buildx \
  .

docker image inspect learn-buildkit-demo:buildx
docker run --rm learn-buildkit-demo:buildx
```

Without `--load` or a corresponding exporter, a `docker-container` builder may keep the result only in the builder's memory/cache **without placing the tagged image into the local Docker Engine image store**.

That is why a build command can report success, yet `docker run learn-buildkit-demo:buildx` tries to pull the image from a registry and cannot find the newly built image: the result **has not been exported to where the local Docker Engine uses it**. Add `--load` when the goal is to run a **single-platform** image locally.

### 5.4. Modifying a Source File and Observing the Cache

In `main.go`, edit the printed message (for example, append `v2`), then rebuild:

```bash
docker buildx build \
  --builder learn-buildkit \
  --progress=plain \
  --load \
  -t learn-buildkit-demo:buildx .
```

The `COPY` and `RUN go build` steps will need to re-run because the source file changed, while pulling the base image and independent steps can still be cached. The cache mount can help the compiler reuse data across `go build` runs.

Do not compare just the duration of a single initial build and a single subsequent build to conclude which change is faster: base image download effects, network, warm/cold cache, host CPU, Buildx driver setup, and BuildKit version all have an impact. To measure empirically, keep input conditions consistent and compare across multiple runs.

### 5.5. Cleaning Up the Lab Environment

When you no longer need the image and builder just created:

```bash
docker image rm \
  learn-buildkit-demo:docker \
  learn-buildkit-demo:buildx

docker buildx rm learn-buildkit
```

Only run this on the **`learn-buildkit` builder created for this lab**. Removing a builder can delete its private build cache/metadata, so check whether anyone else or any CI job is using it. Do not run commands that prune the entire Docker system, BuildKit cache, or volumes on a shared machine just to finish an exercise.

## 6. Output Destinations: --load, --push, and --output

**A successful build** only means the backend finished building and the chosen exporter processed the result as configured. It **does not mean the image is guaranteed to appear in the local image store**.

| Export method | Meaning | When to use |
| --- | --- | --- |
| Default with common `docker` driver | Usually places the image into the local Docker Engine image store | Build and run immediately on the local host |
| `--load` | Exports the image into the local image store (typically `type=docker`) | Testing a single-platform image on the build machine |
| `--push` | Exports the image to the specified registry | CI/CD, deploying from a registry |
| `--output type=local,dest=...` | Exports build output files to a directory on the client machine via supported mechanism | Extracting binaries/artifacts from a build |
| `--output type=oci,dest=...` | Exports an OCI layout/archive format per specific configuration | Exchanging artifacts/packaging according to workflow |
| No appropriate output specified with a separate builder | Result may remain only in the builder cache, not as a local image | Unsuitable if the next step needs local `docker run` |

Example of exporting a binary or file set without needing a container runtime:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS artifact
RUN mkdir -p /out && printf 'generated\n' > /out/result.txt

FROM scratch AS export
COPY --from=artifact /out/ /
```

Build and export files:

```bash
docker buildx build \
  --target export \
  --output type=local,dest=./exported \
  .
```

After the build, `./exported/result.txt` is expected to appear on the machine **running the CLI/build output handler**. This path illustrates the local-style exporter; when using a remote builder or Docker Desktop, understand where output is actually written based on the client/driver exporter behavior.

### 6.1. Multi-Platform Builds

A multi-platform Docker image is usually an **image index/manifest list** referencing per-platform images, such as `linux/amd64` and `linux/arm64`.

Illustrative deployment example **only when a registry and push permissions are available**:

```bash
docker buildx build \
  --builder learn-buildkit \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/my-team/demo:1.0 \
  --push \
  .
```

`registry.example.com/my-team/demo:1.0` is a placeholder, not an actual registry for the exercise. This command may require a builder that supports those platforms; cross-platform builds via QEMU/binfmt, multi-node builders, or cross-compilation have different characteristics and performance. Do not assume every builder can build for every OS/architecture.

You can inspect the builder's platforms:

```bash
docker buildx inspect --bootstrap
```

And inspect the pushed image manifest:

```bash
docker buildx imagetools inspect registry.example.com/my-team/demo:1.0
```

`imagetools inspect` requires a real image that you have permission to access. **By default, many "classic" image stores** do not support loading a multi-platform index with `--load` in the conventional way, whereas containerd-based image stores in modern environments can support multi-platform images better. When the goal is distributing multi-platform images, `--push` to a supported registry is the standard and least ambiguous approach.

## 7. How Does BuildKit Optimize Performance?

### 7.1. Parallelizing Independent Branches

A multi-stage Dockerfile:

```dockerfile
FROM alpine:3.21 AS tools
RUN echo "tools" > /tools.txt

FROM alpine:3.21 AS docs
RUN echo "docs" > /docs.txt

FROM alpine:3.21 AS release
COPY --from=tools /tools.txt /tools.txt
COPY --from=docs /docs.txt /docs.txt
CMD ["sh"]
```

The `tools` and `docs` stages do not depend on each other until `release` needs both results. BuildKit can organize execution according to the DAG, rather than forcing every step to run sequentially in text order. However, actual concurrency depends on the builder, CPU/RAM resources, driver, cache, and worker limits.

When building only a target that does not need another stage, BuildKit can skip the unrelated stage. This makes multi-stage Dockerfiles easy to reuse, though it does not replace the need for clean dependency design.

### 7.2. Selective Build Context Transfer

BuildKit can optimize transferring context data to the builder, especially when only a portion of the source is needed. Even so, **`.dockerignore` remains necessary** to exclude credentials, caches, and unused outputs.

```dockerignore
**/.git
**/node_modules
**/.env
**/.env.*
**/*.pem
**/*.key
**/dist
**/coverage
```

A very small build context **does not prove** it contains no secrets. Conversely, a large context can contain legitimate data; evaluation must be based on the files actually required to build and on restricting builder access permissions.

### 7.3. External Cache for Ephemeral CI

With CI runners created fresh on every run, local cache typically does not persist across jobs. BuildKit supports cache export/import through multiple backends, such as registry cache when supported by the driver:

```bash
docker buildx build \
  --builder learn-buildkit \
  --cache-from type=registry,ref=registry.example.com/my-team/demo:buildcache \
  --cache-to type=registry,ref=registry.example.com/my-team/demo:buildcache,mode=max \
  -t registry.example.com/my-team/demo:1.0 \
  --push .
```

This is a **reference command**, runnable only when the registry, authentication permissions, driver, and security policies are already configured. Supported cache exporters vary across drivers; some features require an appropriate backend/build driver.

For registry-based cache:

- The builder needs read/write permissions to the cache repository.
- Cache data may contain intermediate layers or sensitive build information if the Dockerfile handles secrets improperly.
- Importing cache from an untrusted source must be controlled like any supply-chain artifact.
- A tagging, retention, invalidation, and access-control strategy is required to prevent unbounded cache growth or unintended overwrites.

## 8. How Does BuildKit Relate to Security and the Supply Chain?

BuildKit expands how inputs are supplied and metadata is produced, but **it does not automatically make an unsafe Dockerfile safe**.

### 8.1. Do Not Use ARG or ENV to Pass Secrets

Approaches such as:

```dockerfile
ARG TOKEN
ENV API_TOKEN=$TOKEN
```

are not a secret-protection mechanism: data can leak via image configuration, build history, attestations, or logs depending on the build process. `COPY`ing a secret into one layer and running `RUN rm` in a subsequent layer also does not erase the bytes already stored in the earlier layer.

When a build step needs sensitive information, BuildKit provides secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

And how to pass it to the builder:

```bash
docker buildx build \
  --secret id=build_token,src=/path/to/allowed/token-file \
  --load -t secret-check:local .
```

The path `/path/to/allowed/token-file` is only a placeholder. Do not put real secrets into test projects or print token contents to stdout. A secret mount is not automatically packaged into the final layer, yet **a build script can still intentionally write or exfiltrate the secret**; therefore, only run trusted build code.

BuildKit also supports SSH mounts for cases where builds need to access repositories over SSH, with managed permissions and lifetimes.

### 8.2. The Builder Is a Trust Boundary

With a remote builder, the build environment may receive **source code, context, supplied secrets, and intermediate artifacts** during the workflow. Ask:

- Who operates the builder, and who has permission to run Dockerfiles and control the BuildKit daemon?
- Where are caches and temporary artifacts stored, and for how long?
- Are build containers shared between untrusted code and production code?
- Are secrets scoped per job/repository, and could they be printed to logs or written to layers?
- Are base images, Dockerfile frontends, and output registries controlled by digest/organizational policy?

Running BuildKit in a dedicated container/worker improves operational flexibility, **not automatic security isolation for all workloads**. Reviewing permissions of the daemon, host, worker, network, volumes, and registry remains necessary.

### 8.3. Provenance, SBOM, and Artifact Verification

Buildx offers options supporting provenance/attestations and SBOMs when the backend/output supports them, such as `--provenance` or `--sbom`. The goal is to attach information about the image build process and software components to improve traceability.

However:

- Generating/storing/pushing attestations depends on the Buildx/BuildKit version, driver, and output type.
- Do not assume attestations are preserved when simply using `--load` into every kind of local image store.
- An SBOM does not replace vulnerability scanning, testing, image signing, and release policies.
- When security is a priority, explicitly verify the **image digest**, provenance, builder permissions, and the artifact path to registry/deployment.

## 9. Diagnosing Easily Confused Errors

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| `docker buildx` does not exist | CLI has not installed/loaded the Buildx plugin, old version, or special packaging | `docker version`, `docker buildx version`, check plugin installation |
| `docker build` uses different cache from `docker buildx build` | The two commands select different builders/drivers | `docker buildx ls`, `--builder` flag, Docker context |
| Build succeeds but `docker image ls` does not show tag | `docker-container` builder did not export the image to the local store | Use `--load` for single-platform or `--push` when releasing |
| `docker run` tries to pull despite just building | Result was not loaded with `--load` or tag/context mismatch | `docker image inspect TAG`, `docker context show` |
| `RUN --mount=type=cache` is not recognized | Incompatible frontend/BuildKit or Dockerfile syntax | `# syntax=docker/dockerfile:1`, `docker buildx version`, builder |
| `COPY` cannot find file | Wrong context, file excluded by `.dockerignore`, or source outside context | Check build command, `.dockerignore`, and `COPY` path |
| Multi-platform build reports unsupported platform | Builder/worker/QEMU/binfmt/cross-compiler is unsuitable | `docker buildx inspect --bootstrap`, `--platform` |
| Multi-platform `--load` fails on this machine but works on another | Different driver/image store or multi-platform support capability | Check driver, Docker Engine image store, and exporter |
| BuildKit cache is not reused | Input/args/base image changed, different builder, or cache pruned | Check `--progress=plain` output, builder, cache importer/exporter |
| `--cache-to type=registry` not supported | Driver or image store configuration does not support that exporter | Check driver in `buildx ls`, choose suitable builder |
| `buildx inspect --bootstrap` fails to start | BuildKit container/daemon lacks permissions, resources, or blocked by policy | Check Docker Engine, backend logs, context permissions |
| Image tag exists but won't run on current CPU | Wrong platform/architecture or image index missing matching platform | `docker image inspect`, registry manifest, `--platform` |
| `RUN` installs stale package due to cache | Build step was reused even though external resource changed | Pin versions, update inputs deliberately, review cache policy |
| Registry cache speeds up builds but raises data-leak concerns | Sensitive intermediate layers or metadata may be present | Review Dockerfile, secret mounts, ACLs, retention, and exported data |

### 9.1. Quick Verification Workflow

```bash
# 1. Identify CLI and Docker context
docker version
docker context show

# 2. Identify Buildx and builders
docker buildx version
docker buildx ls
docker buildx inspect

# 3. Identify where the image was exported
docker image ls
docker image inspect learn-buildkit-demo:buildx

# 4. When needing a clear view of each cached step
docker buildx build --progress=plain --load -t learn-buildkit-demo:check .
```

If `docker image inspect` reports that the tag is missing after building with a separate builder, check the exporter before trying to edit the Dockerfile. If `docker buildx build` selects the wrong backend, pass `--builder BUILDER_NAME` explicitly.

### 9.2. Questions to Ask Before Optimizing

1. **Where is the build running?** Integrated Docker Engine, BuildKit container, remote builder, or Kubernetes?
2. **Who manages the cache?** Local per builder or external cache with its own lifecycle/ACL?
3. **Which inputs actually change?** Source code, dependency manifests, base image, build args, or Dockerfile?
4. **Where must the output go?** Local image store, multi-platform registry, or an artifact directory?
5. **Does sensitive data enter the builder?** Secret files in context, `ARG/ENV`, secret mounts, or registry tokens?
6. **How is the result verified?** Run/test the image on the target platform, verify digest/attestation, and validate deployment steps.

## 10. Self-Check Exercises

1. **Is `docker build` a build engine independent of BuildKit?** No. It is a command interface; modern Docker versions typically use BuildKit as the backend.
2. **Does Buildx replace Dockerfiles?** No. Buildx is a plugin for managing/invoking builders; the Dockerfile frontend still interprets the Dockerfile for BuildKit to process.
3. **What is LLB?** The low-level operation graph representation that the BuildKit solver uses to resolve dependencies and caching.
4. **Why is `docker buildx ls` important when two machines produce different build results/performance?** It shows that the builder/driver/endpoint/platforms may differ.
5. **A `docker-container` build reports success, but there is no local image. What should you check?** The exporter; use `--load` to load a single-platform image or `--push` when releasing to a registry.
6. **Why use `--push` for multi-platform images?** A registry can store an index/manifest referencing per-platform images; `--load` capability depends on the local image store.
7. **Is a cache mount the same as layer cache?** No. Layer cache can skip a step altogether, whereas a cache mount helps reuse data when that step re-runs.
8. **Why is a build on a fresh CI runner often slower than on a repeatedly used machine?** The builder's local cache may not exist yet; properly configured external cache helps.
9. **Is `ARG TOKEN` a safe way to pass secrets?** No. Use BuildKit secret/SSH mounts, restrict permissions, and avoid writing secrets to logs/layers.
10. **Does merely switching from `docker build` to `docker buildx build` guarantee faster and more secure builds?** No. You must examine the backend, driver, inputs, cache, resources, Dockerfile, and access policies.
11. **Does `docker buildx inspect --bootstrap` only read status?** Not quite. It can initialize/start the BuildKit backend.
12. **After building, is seeing the tag in `docker image ls` enough to prove the image is correct?** No. You need to check contents, runtime tests, platform, artifact digest, and release criteria.

## References

- [Docker Docs – BuildKit](https://docs.docker.com/build/buildkit/): BuildKit architecture, LLB, caching, and build optimization capabilities.
- [Docker Docs – Docker Build overview](https://docs.docker.com/build/concepts/overview/): components and build operation flow.
- [Docker Docs – Builders](https://docs.docker.com/build/builders/): builder instances, selection rules, and behavior of `docker build` vs. `docker buildx build`.
- [Docker Docs – Build drivers](https://docs.docker.com/build/builders/drivers/): `docker`, `docker-container`, `kubernetes`, and `remote` drivers.
- [Docker Docs – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--builder`, `--platform`, `--load`, `--push`, `--output`, and cache options.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): organizing Dockerfiles, contexts, and cache mounts.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts and SSH mounts.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): multi-platform images and build strategies.

**Mental model:** `docker build` is the **CLI entry point**; the Dockerfile frontend interprets how to build; **BuildKit is the engine for execution, caching, and export**; **Buildx helps select/manage builders and access advanced capabilities**. When investigating or optimizing, identify **which builder**, **which cache**, **which inputs**, and **which exporter** before editing the Dockerfile or concluding an image is ready for deployment.
