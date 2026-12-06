# Parallel Builds and Dependencies Between Stages

## 1. Why Understanding the Dependency Graph Makes Docker Builds Fast and Correct

An application may need to **compile an API**, **generate documentation**, **run tests**, and then **package a runtime image**. When using a multi-stage Dockerfile, not every task has to execute sequentially in the textual order of `FROM` lines. **BuildKit** can represent the work as a **dependency graph** and execute ready branches **in parallel**, within the resource limits and capabilities of the builder.

Two seemingly contradictory statements can both be true:

- Operations that depend on an unavailable result **must wait for that result**.
- Two build branches that do not depend on each other **can** run concurrently, even if written at different places in the Dockerfile.

Distinguishing these two cases matters when optimizing Dockerfiles with BuildKit/Buildx. A Dockerfile with many stages **is not automatically faster**; properly designing `FROM`, `COPY --from`, inputs, and caching is what enables the scheduler to optimize.

This lesson belongs to the **BuildKit and Buildx** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. This knowledge connects to how Docker Engine manages images/layers, Dockerfiles, build optimization, CI/CD, Compose, and supply-chain security. When you understand which stages actually need to run, you can reduce build times, avoid skipped tests, and verify exactly which artifacts get packaged.

**Learning objectives:**

1. Distinguish stages, build operations, and nodes in a dependency graph.
2. Explain BuildKit, the Dockerfile frontend, LLB, and the role of Docker Buildx.
3. Identify dependency edges created by `FROM`, `COPY --from`, and `RUN --mount=...from=...`.
4. Predict which stages are built when selecting `--target` or building the final stage.
5. Design two independent branches so BuildKit has the opportunity to run them in parallel while avoiding unnecessary cache invalidation.
6. Distinguish "a test stage exists" from "a test stage is a mandatory gate for release."
7. Observe builds with `--progress=plain` and troubleshoot slow builds or missing artifacts.

> Examples target Linux containers and Docker CLI with Buildx/BuildKit. Log ordering may vary across builds. This lesson does not assume every machine has the same CPU count, RAM, builder driver, or cache.

## 2. BuildKit and Buildx: What Actually Does the Work?

**BuildKit** is the build engine Docker uses to solve creating images from inputs, featuring a *solver* that orchestrates operations, caching, and execution. **Buildx** is the CLI/plugin interface to control BuildKit's build capabilities, select builders, targets, platforms, and export formats.

A simplified flow:

```mermaid
flowchart LR
    CLI["docker buildx build\nor docker build"] --> Frontend["Dockerfile frontend"]
    Frontend --> LLB["LLB graph\noperations and dependencies"]
    LLB --> Solver["BuildKit solver\ncache + scheduling"]
    Solver --> Workers["Workers\nexecute operations"]
    Workers --> Output["Image/layers\nlocal, registry, or cache"]
```

Concepts to keep distinct:

| Concept | Role |
| --- | --- |
| Dockerfile stage | Block starting with `FROM`, optionally named with `AS` |
| Dockerfile frontend | Translates Dockerfile instructions into build operations and dependencies |
| LLB (*Low-Level Build*) | Low-level representation of the operation graph, inputs, and dependency edges |
| BuildKit solver | Determines operations needed for the target result, leverages cache, schedules ready operations |
| BuildKit worker | Execution environment carrying out operations for the builder/driver |
| Docker Buildx | CLI to create/select builders, invoke multi-target/multi-platform builds, manage outputs |
| Build context | Set of files supplied to the build, usually the trailing directory or a remote source |

**A stage is not identical to a single task.** A single stage can produce multiple LLB nodes (pulling base image, copying source, running commands, etc.). Two stages can execute some operations concurrently, while dependent nodes within each stage must still wait for one another. Thus, "BuildKit runs stages in parallel" is shorthand; more accurately, BuildKit **can concurrently execute graph nodes whose inputs are ready**.

### 2.1. A Dockerfile Is a Result Description, Not Just a Command List

Consider a Dockerfile that builds an application and documentation in two branches, then copies both into a final image. If generating documentation does not need the compiled application output, we should not force it to wait for the app-build stage merely because of textual stage order in the file.

BuildKit uses the relationships expressed in the build graph to determine **what must run first**, rather than assuming every stage must finish sequentially in order of appearance.

### 2.2. Parallel Builds Do Not Mean Buildx "Creates Extra CPUs"

BuildKit **is capable** of parallelizing independent branches, yet actual speed depends on host/VM resources, workers, I/O, network, cache, maximum concurrency, and builder limits. Two CPU-bound or disk-I/O-contending tasks may not finish faster when run simultaneously. Do not treat `docker buildx build` as an automatic guarantee of speedup for every Dockerfile.

## 3. Three Important Types of Dependency Edges in a Dockerfile

### 3.1. `FROM previous-stage`: Inheriting Filesystem and Metadata

```dockerfile
FROM alpine:3.21 AS base
RUN mkdir -p /workspace && echo hello > /workspace/value.txt

FROM base AS package
RUN cat /workspace/value.txt > /result.txt
```

`package` **depends** on the snapshot/config of `base`. It cannot execute an operation using `/workspace/value.txt` before `base`'s output is ready. This is a dependency edge created by `FROM base`.

When using `FROM base`, the downstream stage starts from the **filesystem/config state** of the earlier stage (plus subsequent modifications), not just a single isolated file. Consider whether inheriting excess packages or metadata into the final image is desirable.

### 3.2. `COPY --from=stage`: Depending on Another Stage's Output

```dockerfile
FROM alpine:3.21 AS generator
RUN mkdir /out && echo result > /out/result.txt

FROM alpine:3.21 AS runtime
COPY --from=generator /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

`runtime` uses its own Alpine base and **does not inherit the entire filesystem of `generator`**. Nevertheless, `COPY --from=generator` creates a dependency edge: before copying, BuildKit needs the file from `generator`'s output.

Distinguish:

- `FROM generator`: uses that stage as the **base**.
- `COPY --from=generator`: transfers **specified files/directories** from the source stage to the current stage.
- An earlier stage appearing in the Dockerfile **does not automatically** become a dependency unless an edge links to it.

### 3.3. `RUN --mount=type=bind,from=stage`: Reading Output During a Single Build Step

BuildKit supports mounting another source for a `RUN` instruction to use during execution:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS files
RUN mkdir /out && echo checked > /out/status.txt

FROM alpine:3.21 AS validator
RUN --mount=type=bind,from=files,source=/out,target=/input,ro \
    test -s /input/status.txt
```

Here, `validator` depends on `files` because `RUN` needs to read `/out/status.txt` from that stage. A bind mount is a **temporary input during the RUN step**; the mounted data itself **is not automatically persisted into the target stage's layer**. To keep an artifact in the target image, use `COPY --from` or have the command write to a path outside the mount.

Specific mount syntax and features depend on the Dockerfile frontend/BuildKit; `# syntax=docker/dockerfile:1` selects the published stable syntax channel and does not automatically make all Engine/Buildx versions identical.

### 3.4. Naming Stages to Express Intent

Prefer writing `AS app-build`, `AS docs-build`, and `AS runtime` rather than relying on numeric indexes `--from=0`, `--from=1`. Named stages clarify relationships and are less error-prone when reordering `FROM` blocks.

`COPY --from=...` can also reference an external image or a named build context rather than a local stage. Verify whether a source resolves to a **defined stage**, an **external image**, or a **named build context**, as each has different origins and requirements.

## 4. When Do Stages Run in Parallel and When Must They Wait?

Consider the following graph:

```mermaid
flowchart TD
    Base["Base image"]
    Base --> AppSrc["app-source\nCOPY app.txt"]
    Base --> DocsSrc["docs-source\nCOPY docs.txt"]
    AppSrc --> AppBuild["app-build\nRUN create /out/app.txt"]
    AppSrc --> Test["verify\nRUN verify app"]
    DocsSrc --> DocsBuild["docs-build\nRUN create /out/docs.txt"]
    AppBuild --> Release["release\nCOPY from app-build"]
    DocsBuild --> Release
    Test -. "No edge to release" .-> Note["verify is not required\nfor building release"]
```

Observations:

1. `app-build` must finish its `app-source` dependency before running steps requiring the source.
2. `docs-build` requires `docs-source`, **not** `app-build`. BuildKit **can** run the app and docs branches concurrently.
3. `release` must have **both app and docs artifacts** before completing the corresponding `COPY --from` instructions.
4. `verify` is a separate branch off `app-source`. If `release` does not consume `verify`, having a test stage in the Dockerfile **does not force a release build to run tests**.
5. An operation waiting on two branches (e.g., packaging the final image) is a **convergence point**; it cannot finish before its inputs.

Suppose a single stage contains:

```dockerfile
RUN compile-app
RUN package-app
RUN sign-local-artifact
```

These three instructions form a dependent chain of snapshots; BuildKit **does not split a single stage into three parallel processes** just because commands are on three lines. If `package-app` reads results from `compile-app`, it must wait.

**Rule:** Design independent branches only when tasks **genuinely do not need each other's outputs**. Removing real dependency edges for artificial "parallelism" causes missing artifacts or broken builds.

## 5. Hands-On Lab: Two Independent Branches Converging at Release

The lab below runs on Docker Engine/Buildx supporting the stable Dockerfile frontend. It uses Alpine and two text files, requiring no Java/Go compilers or registry push credentials.

### 5.1. Prepare the Lab Directory

Create a dedicated lab directory **outside your learning-content repository** (for example `docker-dag-lab`). In a POSIX shell such as Bash:

```bash
mkdir docker-dag-lab
cd docker-dag-lab

printf 'PASS: example app\n' > app.txt
printf 'Documentation build example\n' > docs.txt
```

If using PowerShell or Windows Terminal, create the two files using equivalent commands; the Dockerfile only expects `app.txt` to contain `PASS` and `docs.txt` to have text content. Do not store real secrets in the lab directory/build context.

### 5.2. Complete Dockerfile

Create `Dockerfile` with:

```dockerfile
# syntax=docker/dockerfile:1

# APP branch: only reads input app.txt.
FROM alpine:3.21 AS app-source
WORKDIR /src
COPY app.txt ./app.txt

FROM app-source AS app-build
RUN mkdir -p /out \
    && cp /src/app.txt /out/app.txt \
    && printf 'app artifact ready\n' >> /out/app.txt

# DOCS branch: does not inherit app-source/app-build.
FROM alpine:3.21 AS docs-source
WORKDIR /src
COPY docs.txt ./docs.txt

FROM docs-source AS docs-build
RUN mkdir -p /out \
    && cp /src/docs.txt /out/docs.txt \
    && printf 'docs artifact ready\n' >> /out/docs.txt

# Test branch: NOT referenced by release.
FROM app-source AS verify
RUN grep -q 'PASS' /src/app.txt \
    && mkdir -p /proof \
    && printf 'verified\n' > /proof/status.txt

# Release uses outputs from both app and docs branches.
FROM alpine:3.21 AS release
WORKDIR /srv
COPY --from=app-build /out/app.txt ./app.txt
COPY --from=docs-build /out/docs.txt ./docs.txt
CMD ["sh", "-c", "cat /srv/app.txt; cat /srv/docs.txt"]
```

**Actual dependency relationships:**

| Stage | Which stage is needed before it? | Why? |
| --- | --- | --- |
| `app-source` | Alpine base image | `FROM alpine:3.21`, copies `app.txt` |
| `app-build` | `app-source` | `FROM app-source` |
| `docs-source` | Alpine base image | `FROM alpine:3.21`, copies `docs.txt` |
| `docs-build` | `docs-source` | `FROM docs-source` |
| `verify` | `app-source` | `FROM app-source`, reads `app.txt` |
| `release` | `app-build` and `docs-build` | Two `COPY --from` lines create dependency edges |

When building `release`, **`verify` is not a prerequisite**, even though it appears before `release`. Meanwhile `app-build` and `docs-build` are inputs to release and cannot be skipped unless matching results exist in cache.

### 5.3. Build with Buildx and Observe Logs

First verify tooling:

```bash
docker version
docker buildx version
docker buildx ls
```

Then build the image targeting the final stage:

```bash
docker buildx build \
  --progress=plain \
  --target release \
  --load \
  -t build-dag-lab:release .
```

`--progress=plain` prints step logs; `--target release` selects the output stage; `--load` loads a **single-platform** image into the local Docker image store so `docker run` can execute it. On environments with multiple builder drivers, output behavior depends on driver/options; this lab uses a single-platform build.

Test running it:

```bash
docker run --rm build-dag-lab:release
```

Expected output contains the contents of `app.txt`, `docs.txt`, and both `artifact ready` lines. The `verify` stage is **not required** to produce `release` in the current Dockerfile. If the log omits `RUN grep -q 'PASS'`, that is correct behavior, not BuildKit skipping a declared dependency.

**Do not use the order of a few log lines to conclusively prove or disprove parallelism:** very short steps, existing cache hits, or progress-grouping by the tool can mask concurrency. The primary goal is understanding the **dependency graph**, not measuring milliseconds.

### 5.4. Running the Test Stage Explicitly

```bash
docker buildx build \
  --progress=plain \
  --target verify \
  --load \
  -t build-dag-lab:verify .
```

With `--target verify`, BuildKit only needs `verify`'s dependencies, primarily `app-source` and the base image; the docs branch does not need to run.

To prove the check is meaningful, edit `app.txt` to remove `PASS` and **rebuild** target `verify`: `grep -q 'PASS'` exits non-zero and fails the build. Restore `app.txt` to `PASS: example app` before continuing.

A CI pipeline might do:

```bash
# CI must stop if the verify step fails.
docker buildx build --progress=plain --target verify .

# Only when the line above succeeds, build release.
docker buildx build --progress=plain --target release \
  --load -t build-dag-lab:release .
```

This is **pipeline-level control**: the CI script decides to build `release` only if `verify` passes. In the Dockerfile itself, `release` still has no direct dependency edge to `verify`. If someone runs the `release` build command alone, tests **will not run automatically**.

### 5.5. Creating a Dependency Edge So Release Requires Verify

To make testing a **dependency inside the Dockerfile itself**, add a `COPY --from=verify` in `release`:

```dockerfile
FROM alpine:3.21 AS release
WORKDIR /srv
COPY --from=app-build /out/app.txt ./app.txt
COPY --from=docs-build /out/docs.txt ./docs.txt

# New edge forces BuildKit to produce /proof/status.txt in stage verify.
COPY --from=verify /proof/status.txt ./build-check.txt

CMD ["sh", "-c", "cat /srv/app.txt; cat /srv/docs.txt"]
```

If `verify` fails, `release` also fails due to a missing valid input. In exchange, `build-check.txt` ends up in the final image: that is a **design trade-off**, not mandatory for production. You can run tests in CI as in section 5.4, or use a validation step reading another stage's output via a BuildKit mount to form a dependency without keeping proof files in the final image.

Do not assume placing `FROM ... AS test` **above** `FROM ... AS release` ensures tests will execute. There must be a **real graph edge** or a **pipeline gate**.

### 5.6. Lab Cleanup

Once finished and no containers use the test images:

```bash
docker image rm build-dag-lab:release
docker image rm build-dag-lab:verify
```

If you did not build the `verify` target, the second command may report that the image does not exist. Only clean up lab tags you actually created. Do not run `docker system prune -a` or wipe caches/volumes broadly just to conclude this exercise.

## 6. `--target`: BuildKit Builds Only the Required Part of the Graph

`docker buildx build --target STAGE_NAME .` asks for the output of the specified stage, not necessarily executing every stage preceding it in the Dockerfile.

```bash
# Only requires app-source + app-build and base dependencies.
docker buildx build --progress=plain --target app-build .

# Only requires docs-source + docs-build and base dependencies.
docker buildx build --progress=plain --target docs-build .

# Requires app + docs (and direct/indirect dependencies).
docker buildx build --progress=plain --target release .
```

In **modern BuildKit** resolution, stages not directly or indirectly reachable from the target can usually be skipped. This is an important difference from legacy builder behavior, which processed stages preceding the target sequentially.

However, `--target` **does not mean "execute only a single stage."** If that stage uses `FROM base` or `COPY --from=artifact`, BuildKit still requires the results of those dependencies. Cache may avoid re-executing a dependency, yet it **remains a dependency in the graph**.

### 6.1. Confirm the Final Target When Multiple Stages Exist

Without `--target`, building a Dockerfile usually defaults to the **last stage** as the target. If a `debug` stage is appended after `release`, default builds can switch to building `debug` instead of `release`. Consequently, critical CI/CD pipelines should pass `--target release` explicitly when a Dockerfile contains multiple stages for dev/test/packaging.

### 6.2. Techniques to Intentionally Enforce Required Testing

Three strategies exist:

- **Dedicated CI gate:** build `--target verify` and build `release` only upon passing. Cleanly separates test/release and keeps test files out of the final image.
- **Direct dependency:** `release` consumes `verify` output via `COPY --from=verify` or a BuildKit mount. Testing becomes a prerequisite inside the build graph.
- **Release inheriting test:** `FROM verify AS release` if you truly intend to inherit filesystem/config. Weigh carefully, since test-only dependencies may leak into downstream stages or bloat the image.

Choose a strategy based on cache optimization, CI traceability, artifact safety, and runtime image size. Do not treat "a test stage appears in the Dockerfile" as proof that `release` passed tests.

## 7. Stage-Level Parallelism vs. Operation-Level Parallelism

Dependency graphs exist at both levels:

- **Across stages:** the `app-build` and `docs-build` branches can run in parallel because neither depends on the other.
- **Within a stage:** `RUN` and `COPY` steps normally form a sequential chain of snapshots; each step needs the prior step's output, so dependent steps cannot run concurrently.

```mermaid
flowchart LR
    Src["COPY source"] --> A["RUN compile"]
    A --> B["RUN package"]
    B --> C["RUN checksum"]
    OtherSrc["COPY docs"] --> D["RUN generate docs"]
    C --> Final["Final image"]
    D --> Final
```

In this diagram, `compile → package → checksum` is a mandatory chain; `generate docs` can occur concurrently with part of the app chain once its inputs are ready. Do not split steps into extra stages just to invent new names if everything remains sequentially dependent and complicates caching.

### 7.1. Reasons Tasks May Not Appear to Run Concurrently

| Observation | Likely explanation |
| --- | --- |
| Multiple stages execute serially | Stages are linked by `FROM`/`COPY --from` edges or wait on the same input |
| Only `CACHED` appears | Cache reused prior outputs, skipping execution |
| Log order looks sequential | Logs are printed per step; operations finished too quickly to observe overlap |
| Host resources near saturation | CPU, RAM, disk I/O, network, or builder workers are the bottleneck |
| Seemingly independent branches invalidate together | Shared base stage or early `COPY . .` couples both branches to one snapshot |
| Buildx runs yet is no faster | Buildx is the CLI; speedup depends on the work graph and solver/workers |

**There is no guarantee** that two independent `RUN` steps always start at the exact same instant. BuildKit may prioritize cache checks, cap concurrent operations, or wait on base image downloads. What can be stated is that **the graph permits** the scheduler to execute them concurrently once prerequisites are met.

## 8. Optimizing Dependencies and Cache Scope

### 8.1. Principle: A Change Should Only Invalidate What Is Truly Needed

A pattern that causes broad invalidation:

```dockerfile
FROM alpine:3.21 AS common
WORKDIR /src
COPY . .

FROM common AS app-build
RUN sh ./build-app.sh

FROM common AS docs-build
RUN sh ./build-docs.sh
```

This is an **illustrative** pattern; those scripts are not supplied in the lab. Because both branches start from `common` which ran `COPY . .`, changing just `docs.md` alters `common`'s snapshot and invalidates `app-build`'s cache even though the app never uses docs files.

A more isolated design:

```dockerfile
FROM alpine:3.21 AS app-input
WORKDIR /app
COPY app.txt .

FROM app-input AS app-build
RUN mkdir /out && cp app.txt /out/

FROM alpine:3.21 AS docs-input
WORKDIR /docs
COPY docs.txt .

FROM docs-input AS docs-build
RUN mkdir /out && cp docs.txt /out/
```

With these two branches, editing `docs.txt` does not directly alter `app-input`'s snapshot. BuildKit can reuse the app branch cache provided other inputs remain unchanged.

**Note:** using the same base image across two stages **does not necessarily double disk blob storage**; identical content can be shared in the content store/cache. Measure real storage rather than avoiding separate stages out of fear of "copying the whole OS twice."

### 8.2. Caching Follows Dependencies and Inputs, Not Stage Names Alone

Cache hits depend on operation type, source contents, base image, command, configuration, build args, mounts, and associated metadata. When a node changes, nodes depending on its output may need re-evaluation. Branches independent of that node still have the opportunity to reuse prior results.

Example:

- Edit `app.txt`: the app branch rebuilds; docs keeps its cache.
- Edit `docs.txt`: the docs branch rebuilds; app keeps its cache.
- Update the Alpine base image digest: stages starting from that base may rebuild per dependencies.
- Edit a `RUN` step in `app-build`: does not automatically invalidate `docs-build` if they are independent.

This is a **conditional cache mechanism**, not a hard guarantee, because cache may be pruned, differ across drivers/platforms, or contain non-reproducible inputs.

### 8.3. Structuring Dockerfiles by Rate of Change

For Java, Node.js, or Go projects, a helpful layout is:

1. Copy dependency/version manifest files first to download/install dependencies.
2. Keep that step separate from copying frequently changing source code.
3. Copy source and compile/test afterward.
4. For independent branches like docs, codegen, or assets, pass only the inputs each needs.
5. In the final stage, copy only required runtime artifacts without dragging along the entire build toolchain.

Sensible ordering reduces invalidation and improves cacheability; it does not imply every system shares the same optimal Dockerfile.

### 8.4. Cache Mount vs. Filesystem Layer

BuildKit offers `RUN --mount=type=cache` to support package/build tool caches:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/app .
```

This is a **structural template** for a Go project with valid `go.mod`/`go.sum` and source code, not a standalone lab project. A cache mount lets subsequent builds reuse data outside regular layer snapshots; cache contents **are not automatically committed into the final image**. Tools unable to tolerate concurrent access to the same cache may need appropriate sharing settings, such as `sharing=locked`.

Cache mounts reduce network/build work, but **do not turn a dependency chain into two independent branches**. Also never put secrets into caches accessible outside their intended scope; for build-time secrets, use `RUN --mount=type=secret` and proper access controls rather than `ARG`/`ENV` holding tokens.

## 9. Observing BuildKit with Buildx and Distinguishing Cache from Parallelism

### 9.1. Inspecting the Active Builder

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

These commands reveal the active builder and driver. Specific `docker buildx inspect` output depends on the environment; if you need to check a builder's readiness before building, Buildx offers `--bootstrap`, though it may initialize builder resources. Do not create builders or switch production host contexts solely to study dependency relationships.

Common drivers include `docker` and `docker-container`. The driver governs where BuildKit runs, custom configuration options, cache/output behavior, and multi-platform support. For demos using `--load` and a single platform, choose a builder compatible with the local image store.

### 9.2. `--progress=plain` for Reading Operations

```bash
docker buildx build \
  --progress=plain \
  --target release \
  --load \
  -t build-dag-lab:release .
```

Inspect lines tagged `[app-build ...]`, `[docs-build ...]`, or `CACHED`; detail levels vary across frontend/BuildKit versions. To measure execution duration, benchmark with fixed inputs and controlled cache state rather than judging log ordering by eye.

Do not use `--no-cache` to "prove speedup" by directly comparing against a cached build: those are two different test conditions. `--no-cache` is useful in a lab to force re-execution, though it increases build duration and resource load.

### 9.3. Local Cache vs. CI Cache Are Different Scopes

A local builder retains cache on the learner's machine. Ephemeral CI runners may lack previous run caches, so even a well-structured DAG will re-download and re-execute many steps unless external caching is configured.

Buildx supports cache export/import depending on driver and backend, e.g., `--cache-to`/`--cache-from`. This helps CI/CD, though **it does not alter dependency relationships**: it only increases the chance of reusing previously computed nodes. Only push caches to registries/buckets with proper permissions and data-security controls per organizational policy.

## 10. Multi-Platform Builds: Adding Another Dimension to the Graph

A Buildx build can target multiple platforms:

```text
linux/amd64
linux/arm64
```

For each platform, BuildKit must resolve the corresponding dependencies. Some work may be shared or cached across platforms, while toolchain/architecture-dependent work must execute separately. BuildKit **can** schedule tasks concurrently across builder nodes and resources, though throughput depends on native workers, emulation, or cross-compilation.

Illustrative multi-platform release syntax (**do not run without registry push permissions**):

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target release \
  --push \
  -t registry.example.com/team/app:1.0 .
```

`registry.example.com` is only a placeholder. Running this requires a real registry, push credentials, a Dockerfile supporting those platforms, and a builder capable of building the requested architectures. `--push` sends artifacts to the registry; the lab uses single-platform `--load` to avoid mutating external systems.

**Distinguish:**

- *Stage parallelism:* independent docs/app branches within one platform.
- *Platform parallelism:* BuildKit running operations for AMD64 and ARM64 simultaneously.
- *Platform executability:* the image must have matching variants or the builder must support appropriate cross-build/emulation.

`--load` with multi-platform builds has limitations depending on driver and image store, so do not assume it behaves like `--push`. Exporting a multi-architecture image to a registry typically produces an **image index** pointing to multiple platform manifests, each with its own image config and layers.

## 11. Common Mistakes When Designing Dependencies

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "Earlier stages are guaranteed to build" | BuildKit usually resolves only stages reachable from the target | Pass `--target` and verify `FROM`/`COPY --from` edges |
| "Having a test stage before release means release was tested" | Unreferenced test stages can be skipped | Use a CI gate or add a real test dependency edge |
| "Two stages always run in parallel" | They may be serialized by shared base, artifacts, or snapshots | Draw the DAG, identify each step's predecessors |
| "Consecutive `RUN`s in one stage run in parallel" | Snapshots normally chain sequentially | Split into branches only when no data dependency exists |
| "`FROM base AS docs` is unrelated to `base`" | `docs` inherits `base` | Account for the `FROM` edge |
| "`COPY --from=build` doesn't wait on `build`" | `COPY` requires data from `build`'s output | Treat `COPY` as a dependency edge |
| "`COPY . .` is always optimal" | Pulls unrelated files into snapshots and cache keys | Narrow inputs per stage and maintain `.dockerignore` |
| "`CACHED` means the stage isn't in the graph" | Dependency still exists; output was merely reused | Distinguish unreachable skipping from cache hit |
| "Adding Buildx always makes builds faster" | Buildx is a CLI; speed depends on BuildKit solver, workload, and resources | Optimize DAG, measure cache/network/CPU |
| "Same base image duplicates disk per stage" | Content store can share identical layers/blobs | Measure actual storage rather than counting stages |
| "Running release automatically runs CI verify" | CI gates and Dockerfile DAGs are separate layers | Document and validate mandatory pipeline steps |
| "Putting secrets in ARG speeds up cache" | Secrets can leak in metadata/logs/cache | Use BuildKit secret mounts and registry ACLs |
| "Higher concurrency always cuts build time" | CPU/memory/I/O contention can worsen | Monitor resources and bound worker concurrency if needed |

### 11.1. Workflow to Investigate an "Unusually Slow" Build

1. **Verify target and builder:** check `docker buildx ls`, `--target`, and build context.
2. **Trace dependency edges:** which stage uses `FROM`, `COPY --from`, or `RUN --mount=...from=...` from which stage?
3. **Read `--progress=plain` logs:** which step is slow, which is `CACHED`, is base image pulling blocked by network?
4. **Check cache invalidation:** which files changed, is there an early `COPY . .` or a shifting `ARG`?
5. **Check resources:** are CPU, RAM, disk I/O, or builder workers saturated or throttled?
6. **Verify output:** does the image have the right artifacts, target, and platform? Did the test stage actually run?

This sequence isolates **graph**, **cache**, **network**, and **resource** issues without changing multiple variables at once.

## 12. Design Exercises: Choosing the Right Graph for CI/CD

### 12.1. Scenario A — Java API, Frontend, and Documentation

A repository has three tasks: compiling a Java API, building a frontend, and generating docs. The final image only needs the JAR and static assets; docs are exported as a separate CI artifact.

Draw a DAG so that:

- Java and frontend branches can run independently.
- Release requires **JAR + static assets**, without accidentally depending on docs if docs are not served at runtime.
- Java tests are a mandatory pipeline step (or an explicit dependency), never assumed to have run merely because a test stage sits above release.
- Editing only docs leaves app and frontend caches intact.

Explain which stages build under `--target release` vs. `--target docs`.

### 12.2. Scenario B — Tests That Do Not Run

A Dockerfile looks like:

```dockerfile
FROM alpine:3.21 AS test
RUN echo "test phase"

FROM alpine:3.21 AS release
RUN echo "release phase"
CMD ["true"]
```

You run:

```bash
docker buildx build --progress=plain --target release .
```

Question: Must stage `test` run? **No**. Even though `test` appears earlier, `release` has no edge to `test`. Propose two ways to guarantee tests run before release: one at the pipeline level and one via a real dependency inside the Dockerfile.

### 12.3. Scenario C — Editing One File Rebuilds Both Branches

A Dockerfile has `FROM alpine AS common` followed by `COPY . .`, then two stages `FROM common AS api` and `FROM common AS docs`. Only `docs.md` changes, yet both branches lose their cache.

Fix the design so the API depends only on API inputs and docs depends only on docs inputs. Explain why `common`'s cache key caused widespread invalidation.

### 12.4. Review Questions

1. How do BuildKit and Buildx differ in role?
2. What is LLB and why is it suited for representing dependencies?
3. If a Dockerfile has five stages, are all five guaranteed to build when targeting the final stage?
4. What dependency relationship does `FROM base AS app` create?
5. How does `COPY --from=builder` differ from `FROM builder` in terms of data and metadata used?
6. Can `RUN --mount=type=bind,from=...` create a dependency between stages?
7. Why can't two consecutive `RUN` instructions in the same stage normally run in parallel?
8. How does a cache hit differ from a stage omitted from the target graph?
9. Why does placing a `test` stage before `release` not guarantee tests run?
10. If you want `release` to require passing tests, at which layers can that be enforced?
11. Why does `COPY . .` in a shared stage easily cause invalidation across multiple branches?
12. When running `--target docs-build`, does BuildKit need to execute `app-build`?
13. Why do multiple independent branches not always mean faster build times?
14. How do `--load` and `--push` differ in output destination and permission requirements?
15. Why is multi-platform building not the same as parallelism between stages?

**Takeaway:** BuildKit optimizes builds using a **dependency graph**, rather than simply executing the entire Dockerfile sequentially from top to bottom. Independent branches can be solved in parallel with separate caches; nodes linked by `FROM`, `COPY --from`, or `RUN --mount=...from=...` must wait on their inputs. Specify `--target` explicitly, isolate sources per branch, enforce mandatory test steps, and verify real artifacts before deploying images.
