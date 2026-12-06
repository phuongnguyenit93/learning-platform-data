# Selecting a target stage with --target

## 1. Why select a target stage in a multi-stage build?

A single Dockerfile can **compile an application**, **run tests**, and produce a **lean runtime image**. Each part can sit in its own *stage*, started by a `FROM` instruction. When wanting to test only the compilation step, a developer does not need to package all the way to the production image. Conversely, when releasing to production, you do not want to accidentally export an image containing compilers, debuggers, and test tools.

The **`--target`** option addresses this need: it instructs the Docker builder to produce the **output of a specified stage** in a multi-stage Dockerfile, rather than defaulting to the final stage. This is a **build-time** option, not a container startup parameter.

This lesson belongs to the **Multi-stage builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Selecting the right target connects concepts across Dockerfiles, BuildKit/Buildx, images and layers, cache optimization, CI/CD testing, Compose deployments, and supply chain security.

After this lesson, learners can:

1. Specify a target stage using `docker build --target` or `docker buildx build --target`.
2. Explain the relationship between the **default final stage**, the **selected stage**, and the **dependencies** the builder must execute.
3. Create a Dockerfile containing `builder`, `test`, `debug`, and `runtime` stages and verify differences in the build results.
4. Use `build.target` in Docker Compose and choose the right image when CI/CD builds multiple targets.
5. Avoid the misconceptions that "placing a test stage before runtime guarantees tests run," "selecting a target skips building its dependencies," or "building the test target already ran the test container."
6. Observe dependency/cache resolution with BuildKit and prevent accidentally shipping a debug image to production.

> **Lab prerequisites:** Docker Engine running Linux containers, Docker CLI with Buildx when running `docker buildx` commands, and permission to pull base images. The examples use Alpine and a dedicated lab directory. Do not run build/push commands against an unintended production Docker host or registry.

## 2. Multi-stage builds and the default final-stage rule

Each `FROM` instruction begins a new stage. You can assign a name with `AS`:

```dockerfile
FROM alpine:3.21 AS builder
RUN mkdir -p /out && echo artifact > /out/result.txt

FROM builder AS test
RUN test -s /out/result.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

The Dockerfile above has three stages:

| Stage | Responsibility | Contents exportable as an image |
| --- | --- | --- |
| `builder` | Create `/out/result.txt` | Base image and artifacts/build dependencies of the builder stage |
| `test` | Verify artifact | Filesystem/config state after the verification step |
| `runtime` | Copy runnable artifact into a separate base image | Lean runtime image without carrying the full build environment |

Without `--target`, the following command picks the **last stage of the Dockerfile**—here, `runtime`:

```bash
docker build -t myapp:default .
```

Using `--target` changes the build's **output endpoint**:

```bash
docker build --target builder -t myapp:builder .
docker build --target test -t myapp:test .
docker build --target runtime -t myapp:runtime .
```

When the target is `builder`, the image is exported from the end state of `builder`; when the target is `test`, it exports from `test`; and similarly for `runtime`. The tags here are local user-assigned names for easy comparison. `--target` does not automatically tag an image using the stage name.

### 2.1. Syntax of related commands

```text
docker build [OPTIONS] PATH | URL | -

docker build --target STAGE_NAME -t image-name:tag CONTEXT

docker buildx build --target STAGE_NAME \
  --load -t image-name:tag CONTEXT
```

Where:

- `--target STAGE_NAME` or `--target=STAGE_NAME`: name of the stage whose output to produce.
- `-f Dockerfile`: use a non-default Dockerfile name when needed.
- `-t repository:tag`: assigns a tag to the **resulting image**; completely distinct from the target name.
- Trailing `.`: the **build context** is the current directory from which `COPY`/`ADD` read files.
- Buildx `--load`: requests exporting a **single-platform** build result into the local Docker image store for inspection via `docker run` (output capabilities depend on driver and configuration).
- `--progress=plain`: prints step-by-step logs to observe which stages build or hit cache.

In standard BuildKit-backed builds, `docker build` also accepts `--target`. `docker buildx build` allows using Buildx to select/control builders and richer output modes. Do not confuse `--target` with `--platform`: **target selects a stage**, whereas **platform selects the OS/CPU architecture of the image**.

### 2.2. Name stages instead of relying on positional order

Dockerfiles can reference stages by index in some contexts, yet descriptive names like `builder`, `test`, and `runtime` are preferable:

```dockerfile
FROM alpine:3.21 AS builder
RUN echo ready > /out.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out.txt /out.txt
```

Stage names make reordering or inserting new stages less error-prone. In CI, `--target runtime` also communicates intent more clearly than numeric references.

**Note:** If you accidentally add a new stage after `runtime`, builds **without `--target`** switch their default to that new stage. Release pipelines should explicitly declare the release target to avoid shipping a debug/test stage by mistake.

## 3. When selecting a target, which stages actually build?

The `--target` flag **does not mean running only a single stage**. The target stage may depend on outputs from other stages via `FROM`, `COPY --from`, or BuildKit operations such as `RUN --mount=...from=...`. The builder must still resolve those dependencies.

Example:

```mermaid
flowchart TD
    Base["Alpine base image"] --> Builder["builder\nCreate artifact"]
    Builder --> Test["test\nRUN checks"]
    Builder --> Debug["debug\nAdd tools/logs"]
    Builder --> Runtime["runtime\nCOPY --from=builder"]
    RBase["Alpine runtime base"] --> Runtime
```

Assume `runtime` has an edge only to `builder`, and **no edge to `test` or `debug`**:

| Target option | Stages needed by dependency | Independent stages that may be skipped |
| --- | --- | --- |
| `--target builder` | `builder` and its base image/inputs | `test`, `debug`, `runtime` |
| `--target test` | `builder → test` | `debug`, `runtime` |
| `--target debug` | `builder → debug` | `test`, `runtime` |
| `--target runtime` | `builder → runtime` (and runtime base) | `test`, `debug` |
| No `--target`, if `runtime` is last | Same as `--target runtime` | `test`, `debug` |

**The key concept is _reachable dependencies_**, i.e., operations with a dependency path leading to the requested output. With BuildKit, a stage present in the Dockerfile that is **not referenced directly or indirectly by the target** generally does not need to execute.

```mermaid
flowchart LR
    Input["Input app.txt"] --> Build["builder\nCOPY + RUN"]
    Build --> Tests["test\nRUN assertions"]
    Build --> Debug["debug\nRUN inspection"]
    Build --> Runtime["runtime\nCOPY artifact"]
    Tests -. "No dependency edge" .-> Note["Selecting runtime does not automatically run tests"]
    Debug -. "No dependency edge" .-> Note
```

With the **legacy builder**, history included behavior that processed preceding stages more than BuildKit requires. This lesson covers modern BuildKit/Buildx: resolving dependencies rather than blindly running every stage sequentially by file position.

### 3.1. Edges from `FROM`

```dockerfile
FROM alpine:3.21 AS prepare
RUN echo prepared > /prepared.txt

FROM prepare AS test
RUN test -s /prepared.txt
```

`test` **inherits** the filesystem/configuration of `prepare`. Building target `test` requires the output of `prepare`.

### 3.2. Edges from `COPY --from`

```dockerfile
FROM alpine:3.21 AS compile
RUN echo binary > /binary.txt

FROM alpine:3.21 AS runtime
COPY --from=compile /binary.txt /app/binary.txt
```

`runtime` **does not inherit the entire `compile` environment**, yet still needs a file from `compile`'s output. Thus, `compile` belongs to the graph solved when building target `runtime`.

### 3.3. Edges from BuildKit mounts

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN echo evidence > /status.txt

FROM alpine:3.21 AS checker
RUN --mount=type=bind,from=source,source=/status.txt,target=/tmp/status.txt,ro \
    test -s /tmp/status.txt
```

Stage `checker` depends on `source` because its `RUN` operation reads a file from that stage. The bind-mounted file here is only a **temporary input for the `RUN` step**; it is not kept in `checker`'s output filesystem layer. This pattern is useful when you want a verification dependency without copying the entire output into the final image.

### 3.4. Cache hits differ from unchosen stages

When logs show `CACHED`, BuildKit **had that dependency yet could reuse a stored result** instead of re-running the step. A stage unreachable from the target may not be solved at all; that differs from being reachable where all steps hit cache.

Never conclude "tests ran" simply from seeing other stages marked `CACHED`. Know which target was built and examine logs/evidence confirming the test target.

## 4. Hands-on: Dockerfile with builder, test, debug, and runtime

This is a self-contained lab to **directly observe `--target`**. It uses a text file in place of real application code, yet the same principles apply to JARs, Go binaries, frontend static assets, and Docker services.

### 4.1. Prepare the build context

Open a POSIX terminal (Bash, zsh, or Linux shell) in a **separate** experiment directory without writing files into the learning module:

```bash
mkdir target-selection-lab
cd target-selection-lab

printf 'PASS: Docker multi-stage target\n' > app.txt
```

The file `app.txt` acts as an input. The `PASS:` prefix lets the test stage verify it received the expected data. On PowerShell, create `app.txt` with the corresponding file-writing command, paying attention to encoding and line endings.

### 4.2. Full Dockerfile

In the same directory, create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: produce artifact from source data.
FROM alpine:3.21 AS builder
WORKDIR /src
COPY app.txt ./app.txt
RUN mkdir -p /out \
    && cp /src/app.txt /out/result.txt

# Stage 2: test artifact; fail if input lacks PASS:.
FROM builder AS test
RUN grep -q '^PASS:' /out/result.txt \
    && printf 'verified\n' > /out/test-result.txt
CMD ["cat", "/out/test-result.txt"]

# Stage 3: analysis environment, not intended for production.
FROM builder AS debug
RUN printf 'debug stage enabled\n' > /out/debug-info.txt
CMD ["sh", "-c", "cat /out/result.txt /out/debug-info.txt"]

# Stage 4: lean runtime; needs only artifact, not test tools.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/result.txt ./result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Technical points:

- `builder` creates `/out/result.txt`.
- `test` inherits builder, runs `grep`, and writes `/out/test-result.txt` if satisfied.
- `debug` inherits builder and adds a debug file; it does not require `test` to finish.
- `runtime` starts from a **separate Alpine base**, copies a single artifact from builder, and runs under a non-root numeric UID/GID. Compilers and test tools are not dependencies of the runtime stage.
- `runtime` sits at **the end of the Dockerfile**, so an untargeted build also exports runtime in this example.
- `CMD` executes when a container starts; `RUN` executes at build time. Therefore `RUN grep ...` in the test target can fail **during the build**, before running a container.
- The lab container just `cat`s a file and exits; that is proper behavior for a build-focused example, not a long-running web service.

### 4.3. Check Docker/Buildx

```bash
docker version
docker buildx version
docker buildx ls
```

Ensure you are connected to the intended Docker daemon/context. If `docker buildx` is unavailable, check compatible plugin installation or use `docker build --target` with a BuildKit-enabled Docker Engine. Do not install plugins or alter Docker configuration on another machine just for an exercise.

### 4.4. Export an image from target `builder`

```bash
docker buildx build \
  --progress=plain \
  --target builder \
  --load \
  -t target-lab:builder .
```

The builder image has a filesystem containing `/out/result.txt` and inherited base config, **not an optimized runtime image**. You can inspect it:

```bash
docker image inspect \
  --format 'id={{.Id}} cmd={{json .Config.Cmd}}' \
  target-lab:builder
```

`--load` saves the single-platform build into the local store. If you only want to verify the build succeeds without `docker run`, pick an output strategy suited to your builder rather than assuming every driver/exporter behaves identically.

### 4.5. Export an image from target `test` and run it

```bash
docker buildx build \
  --progress=plain \
  --target test \
  --load \
  -t target-lab:test .

docker run --rm target-lab:test
```

Building target `test` forces BuildKit to resolve `builder → test`. Running the container prints `verified` from the `CMD` defined in the test stage.

**Important:** The check `grep -q '^PASS:' ...` ran **while building the test image**, not because `docker run target-lab:test` executed `RUN` again. Running the container only executes `CMD ["cat", ...]`. Changing `app.txt` so the test fails causes the test target build to fail before producing a new image.

### 4.6. Export an image from target `debug`

```bash
docker buildx build \
  --progress=plain \
  --target debug \
  --load \
  -t target-lab:debug .

docker run --rm target-lab:debug
```

The output contains the artifact and `debug stage enabled`. The debug image adds diagnostic files/settings unnecessary for runtime. In real applications, a debug stage may contain debuggers, symbols, or diagnostic utilities; **do not release this stage as a production image** if it is meant for internal use only.

### 4.7. Export the production image from `runtime`

```bash
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .

docker run --rm target-lab:runtime
```

Running it outputs `PASS: Docker multi-stage target` from the copied file. Building runtime does not require stages `test` or `debug` because it has no dependency edge to them.

To compare default behavior:

```bash
docker buildx build \
  --progress=plain \
  --load \
  -t target-lab:default .
```

In this Dockerfile, an untargeted build exports **runtime** because it is the last stage. If stages were reordered, putting `debug` last without passing `--target`, the default build could ship **debug**—a real risk in release pipelines.

### 4.8. Clean up lab images

When done, if no containers still use them:

```bash
docker image rm target-lab:builder
docker image rm target-lab:test
docker image rm target-lab:debug
docker image rm target-lab:runtime
docker image rm target-lab:default
```

Remove only tags you actually created. If a tag does not exist or is used by a container, inspect before acting; do not run `docker system prune -a` to clean up a single lab.

## 5. Does `--target` run every preceding stage?

**No**, under standard BuildKit. Consider `test` and `debug` positioned before `runtime` in the example above. When invoking `--target runtime`:

- `runtime` must be produced as the result.
- `builder` is required because `COPY --from=builder` supplies an artifact to runtime.
- `test` and `debug` may **not be executed**, even though they sit earlier in the Dockerfile.
- If `builder` already has matching cache, builder steps may also show `CACHED` instead of running again.

```mermaid
flowchart TD
    S["app.txt"] --> B["builder\nCOPY + RUN"]
    B --> T["test\nRUN grep"]
    B --> D["debug\nRUN create marker"]
    B --> R["runtime\nCOPY --from=builder"]
    R --> O["Target runtime image"]
```

The graph shows a path from `builder` to `runtime`, and no path from `test` to `runtime`. Therefore:

**A stage existing in the Dockerfile does not prove it executes on every build.** If release policy requires passing tests, build either an **actual dependency** or a **pipeline test gate**.

### 5.1. Reproduce a failing test while runtime still builds

In the lab, edit `app.txt` to a line not starting with `PASS:`, for instance:

```bash
printf 'FAIL: missing approval marker\n' > app.txt
```

Then try:

```bash
# Target test must fail because grep does not find ^PASS:.
docker buildx build --progress=plain \
  --target test --load -t target-lab:test .

# Target runtime can still build, because it does not depend on test.
docker buildx build --progress=plain \
  --target runtime --load -t target-lab:runtime .
```

The first step will exit non-zero; this is an **intentional** failure to demonstrate the point. In a CI script with `set -e`, the script halts after the failed test command—that is a pipeline gate mechanism, not a Dockerfile edge. Running the runtime command separately manually demonstrates the difference.

Restore the input before continuing:

```bash
printf 'PASS: Docker multi-stage target\n' > app.txt
```

After building runtime with the FAIL input, the local tag `target-lab:runtime` points to an image containing FAIL. Rebuild from the PASS input and verify output before treating it as a passing build.

### 5.2. Targeting test does not automatically run CMD

`--target test` only **builds** the test stage. It does not automatically execute the test stage's `CMD` when the build ends. Only build instructions like `RUN` in the test stage execute during the build; to test runtime behavior of a test image, run `docker run` against the loaded image or use an appropriate pipeline test step.

This is the difference between "**building target test passed**" and "**the test container ran**." Understand whether tests reside in `RUN` or `CMD` to design accurate CI gates.

## 6. How to ensure tests are mandatory before building runtime

There are two common strategies, each establishing control at a different layer.

### 6.1. Approach A — CI runs target test before target runtime

A POSIX shell pipeline can do:

```bash
set -eu

# If the test stage's RUN fails, the script stops.
docker buildx build \
  --progress=plain \
  --target test \
  --load \
  -t target-lab:test .

# Reached only when the command above succeeds.
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .

# Smoke test the resulting runtime image.
docker run --rm target-lab:runtime
```

`set -e` makes the shell stop if a simple command fails per shell rules; `set -u` catches undefined shell variables. In PowerShell, use native command exit code checks rather than copying `set -eu` verbatim.

With this approach:

- The Dockerfile **has no dependency edge from runtime to test**.
- The CI pipeline creates a **workflow gate**: preventing release steps if building the test target errors out.
- You can publish the runtime image by digest after tests and other security checks pass.
- Someone running `docker build --target runtime` directly on a laptop can still bypass tests. Hence, release policy must be enforced in the pipeline.

For instance, a test stage containing only `RUN grep` is a **build-time** check. If application unit tests are invoked only via `CMD`, the pipeline must also **run the test container** and check its exit code; build success alone does not verify that `CMD` tests ran.

### 6.2. Approach B — Create an actual dependency from runtime to test

In the lab Dockerfile, modify the runtime stage:

```dockerfile
FROM alpine:3.21 AS runtime
WORKDIR /app

COPY --from=builder /out/result.txt ./result.txt

# Output from test stage turns test into a dependency of runtime.
COPY --from=test /out/test-result.txt ./verification.txt

USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Now building target `runtime` requires both `builder` and `test`. If `grep` in test fails, the test artifact is never created to be copied, and the runtime build fails.

In exchange, `verification.txt` sits in the runtime image. If it is intentional, non-sensitive build evidence, that may be acceptable; never copy logs, test data, or secrets into an image merely to establish a dependency.

An advanced BuildKit option is bind-mounting test output **only during a verification operation**:

```dockerfile
# syntax=docker/dockerfile:1

# Keep builder/test stages as in the lab example.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/result.txt ./result.txt

# Establish dependency from runtime to test without keeping the mounted file.
RUN --mount=type=bind,from=test,source=/out/test-result.txt,target=/tmp/verification.txt,ro \
    test -s /tmp/verification.txt

USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

The pattern above uses BuildKit syntax and relies on `test` actually creating `/out/test-result.txt`. Bind-mounted data is present temporarily while `RUN` executes; it does not persist as a file in the image filesystem. Still, this remains a build step and should be tested on the Dockerfile frontend/BuildKit version in use.

### 6.3. Why not use `FROM test AS runtime` in every case?

You could write `FROM test AS runtime`, causing runtime to inherit the **entire filesystem and configuration** of the test stage. Yet the purpose of multi-stage builds is usually separating toolchain/test dependencies from the live runtime image. Inheriting `test` risks dragging compilers, source code, or unneeded config into runtime.

| Strategy | Mandatory tests when building runtime? | Effect on final image |
| --- | --- | --- |
| Standalone `test` stage unreferenced by runtime | No | Lean runtime, yet direct runtime builds can skip tests |
| CI gate running `--target test` before `runtime` | Yes, in the **CI workflow** | No need to add test files into runtime |
| Runtime uses `COPY --from=test` | Yes, in the **Dockerfile DAG** | Copied file exists inside runtime |
| Runtime uses `RUN --mount=...from=test` | Yes, in the **BuildKit DAG** | Verification dependency without retaining mounted contents |
| `FROM test AS runtime` | Yes | Inherits test filesystem/config, potentially bloating or weakening image security |

**There is no single "best" approach for every repo.** A pipeline enforcing release permissions, tests, and separate scans is often easier to audit. A Dockerfile with a real test dependency lowers the risk when someone builds a release outside the pipeline. The two mechanisms complement each other.

## 7. Using `build.target` in Docker Compose

Docker Compose lets you set the target stage inside a service's `build` section. This applies `--target` **declaratively** instead of relying on individuals passing different CLI flags.

Example `compose.yaml` for the lab:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      target: runtime
    image: target-lab:compose-runtime

  diagnostics:
    profiles: ["debug"]
    build:
      context: .
      dockerfile: Dockerfile
      target: debug
    image: target-lab:compose-debug
```

Here:

- `app.build.target: runtime` tells Compose to build the Dockerfile's `runtime` stage.
- `diagnostics.build.target: debug` builds the `diagnostics` service image from stage `debug`.
- `profiles: ["debug"]` keeps the diagnostics service out of the default Compose workflow.
- `image` names the resulting tag; it **does not replace** stage selection in `build.target`.
- Stage `test` is not automatically selected by this config. If testing is a CI gate, run a separate pipeline step or add a real Dockerfile dependency.

Verify the config:

```bash
docker compose config
docker compose build app

# Build the debug service only when intentionally needed.
docker compose --profile debug build diagnostics
```

Because the lab uses `CMD cat` and exits immediately, you can run each container as a short-lived task:

```bash
docker compose run --rm app
docker compose --profile debug run --rm diagnostics
```

**This is not a long-running web service.** Exiting with code 0 after printing output is expected. When using Compose for a real API, `CMD`/`ENTRYPOINT` must run the service process, with appropriate networks, volumes, environment, secrets, healthchecks, and restart policies configured.

### 7.1. How does a Compose target differ from a Buildx target?

Do not mix up these contexts:

- `docker buildx build --target debug ...`: selects the target **Dockerfile stage** for that Buildx command.
- `services.app.build.target: debug`: Compose declares the **Dockerfile stage** for service `app`'s image.
- `docker compose build app`: `app` is the **Compose service name**, not a stage.
- `-t target-lab:debug` or `image: target-lab:compose-debug`: this is an **image tag**, not a stage.

Compose can recreate containers from new images after building in appropriate workflows. However, merely running `docker compose restart` on an existing container does not switch its image to a different stage; you must build a new image and recreate the container to change image contents.

### 7.2. Do not let debug config leak into production

A Compose project sharing files across dev and production should set targets explicitly or use controlled override files/profiles. When cutting a release, CI should verify the actual image has the right configuration and filesystem, rather than trusting a `:prod` tag blindly.

If production deploys images built and pushed by CI, deploy using **approved image references** (e.g., `repository@digest`) rather than letting every host rebuild from source with potentially differing targets. Stage targeting is a build pipeline decision; digests identify the final deployed artifact.

## 8. Choosing targets to optimize caching and build times

`--target` avoids building unneeded branches, yet real performance still depends on **BuildKit cache**, Dockerfile layout, CPU/RAM, I/O speed, and registry speed.

### 8.1. Cache is shared across targets with common dependencies

In the lab:

- Building `--target test` requires `builder`.
- Building `--target runtime` also requires `builder`.
- If inputs do not change and BuildKit cache remains valid, the runtime build can **reuse** `builder`'s result from the test build.

This reduces duplicated work without merging tests and runtime into a single image. Cache is not guaranteed, however: different builders, cleared caches, different platforms, or modified inputs cause steps to re-run.

### 8.2. COPY/ARG ordering governs invalidation scope

Pattern for a Go application (illustrative structure, **not a standalone runnable lab without source/modules**):

```dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM build AS unit-test
RUN go test ./...

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

Goals here:

1. Copy dependency manifests first so module downloads can stay cached when source changes without changing dependencies.
2. Compile into artifact `/out/server` in the build stage.
3. Expose target `unit-test` for CI.
4. Create runtime from a different base and copy only the executable.

Go-specific note: the runtime image must have libraries/certificates the binary actually needs; setting `CGO_ENABLED=0` alone does not prove the app has root CAs or timezone data. If tests require external services, the test environment/stage must supply compatible dependencies.

**Easy-to-miss detail:** runtime in this Go example does not reference `unit-test`, so building runtime alone does not guarantee tests ran. Use a CI gate or add a test dependency.

### 8.3. Independent branches can be solved in parallel by BuildKit

If two branches `frontend-build` and `backend-build` do not depend on each other, BuildKit can solve ready operations concurrently. When target `runtime` uses `COPY --from` on both, the builder needs both results before exporting the final image.

In our current lab, both `test` and `debug` depend on `builder`, while `runtime` **does not depend on them**. Targeting `runtime` does not make BuildKit "leverage parallelism" by running `test` and `debug`; it actively avoids unnecessary work in the DAG.

### 8.4. Observe instead of guessing

```bash
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .
```

Logs may show `CACHED` for previously solved `builder` steps; read step-by-step logs to tell cached steps from re-executed ones. Do not conflate:

- **Stage skipped because unreachable**: not part of the requested output.
- **Cached step**: still a dependency, yet reused a stored result.
- **Re-executed step**: needed to run due to a cache miss or changed input.

`--no-cache` can help when **intentionally** benchmarking steps in a lab, but should not be the default fix for "slow builds"; it discards cache benefits and increases duration, network traffic, and power consumption.

## 9. Building targets for one or multiple platforms

`--target` and `--platform` control **two separate axes** of a build.

```bash
# Runtime for Linux/AMD64, exported to the local image store.
docker buildx build \
  --platform linux/amd64 \
  --target runtime \
  --load \
  -t target-lab:amd64 .
```

You need a builder capable of building the requested platform (native execution, cross-compilation, or suitable emulation). Running an AMD64 image on an ARM64 host requires verifying execution/emulation support; a successful build does not imply native runtime support.

A real pipeline may build multi-platform images:

```bash
# Syntax example; DO NOT run without a registry and push permissions.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target runtime \
  --push \
  -t registry.example.com/team/app:1.0 .
```

`--push` **uploads the image to a registry**, rather than just saving locally. The registry name in the example is hypothetical. The builder must support those platforms and the repository must allow pushes. Multi-platform artifacts can be exported as an image index pointing to per-platform manifests.

`--load` normally fits **single-platform** lab outputs; loading multi-platform builds into a local image store depends on driver/image-store capabilities. Do not treat `--load` and `--push` as wholly interchangeable.

### 9.1. Target selection does not automatically guarantee final image architecture

A stage can use platform variables and cross-compilation:

```dockerfile
# Illustrative structure; requires corresponding toolchain and source.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

`BUILDPLATFORM` determines where the builder stage runs; `TARGETOS`/`TARGETARCH` receive target values supplied by BuildKit when declared in the stage for `RUN`. This pattern needs a real Go project, binary/toolchain verification, and appropriate runtime dependencies. Selecting `--target runtime` does not automatically fix cross-compilation errors or guarantee the image runs on every platform.

## 10. Verifying the right artifact when bringing targets into CI/CD

A reliable release workflow may look like:

```mermaid
flowchart LR
    Src["Source commit"] --> Test["Build target test\nRun required checks"]
    Test --> Gate{"Pass?"}
    Gate -->|No| Fail["Halt pipeline"]
    Gate -->|Yes| Build["Build target runtime"]
    Build --> Scan["Scan / policy / smoke test"]
    Scan --> Publish["Push release image"]
    Publish --> Pin["Record manifest/index digest"]
    Pin --> Deploy["Deploy by digest"]
```

To prevent "wrong target" mistakes, pipelines should record and verify:

| Information to record | Why is it important? |
| --- | --- |
| Source commit and Dockerfile path | Identifies exact code and Dockerfile built |
| Invoked `test`/`runtime` targets | Confirms test gate and release stage |
| Builder/BuildKit version and platform | Aids reproducibility and diff analysis |
| Test and scan results | Avoids confusing "build succeeded" with "tests passed" |
| Repository/tag and post-push registry digest | Ties the specific artifact to the release |
| Deployment config, timestamp, and smoke test results | Confirms how the artifact actually runs |

**Never deploy just because a `:prod` tag exists** without knowing which target produced it. Tags are mutable references; digests pin the published artifact. Local `docker image inspect` output reveals `Config.Cmd`, `Config.Entrypoint`, `Config.User`, `RootFS`, and metadata to assist verification, though it does not replace testing the real program.

### 10.1. Inspecting local images after building

```bash
docker image inspect \
  --format 'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  target-lab:runtime

docker image inspect \
  --format 'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  target-lab:debug

docker image ls target-lab
```

Compare `CMD`, `USER`, and filesystem/behavior. In the lab, the debug/test images may not be much larger because each stage holds only one small file; in real apps, dependencies/compilers/debuggers create substantial size differences.

If you need to compare image sizes, `docker image ls` works, yet **image size alone does not prove security**. Review the user, exposed ports, included binaries/packages, whether secrets were copied in, and scanner outputs.

### 10.2. When one Dockerfile serves multiple purposes

Clear stage names keep CI consistent:

- `deps`: download/install dependencies with intentional caching.
- `builder`: compile/bundle.
- `test`: run lint/unit tests.
- `debug`: support diagnostics.
- `runtime` or `release`: contain only artifacts needed for operations.

These are **suggested conventions**, not a mandatory Docker list. Align names with your team's release policy; in pipelines, invoke the target stage by name rather than relying on last-stage placement.

## 11. Common errors when using `--target`

| Symptom or false assumption | Possible cause | How to check/fix |
| --- | --- | --- |
| `target stage "..." could not be found` | Misspelled stage name or Dockerfile lacks `AS stage-name` | Check `FROM ... AS ...` and the `-f` Dockerfile actually used |
| Built `runtime` target without seeing test steps | Runtime does not depend on test | Add a CI gate or `COPY --from=test`/mount edge |
| Selected `--target test` yet see no `CMD` output | `CMD` runs only at container startup | Put checks in `RUN` or execute the test image via `docker run` |
| Selected `--target builder` and image is huge | Builder retains toolchain/source and dependencies | Release only the runtime target built from a lean base |
| Omitted `--target` and received debug image | Debug is the last stage | Specify `--target runtime` in CI |
| `COPY --from=builder` reports file not found | Artifact not generated or put at wrong path | Check paths, `RUN` logic, and source stage output |
| `COPY --from=stage` tries to pull image from registry | Misspelled stage name interpreted as external source | Check stage names and named contexts for typos |
| Build finishes yet `docker run` cannot find local image | Buildx driver/output did not load image | Use `--load` for single-platform labs or inspect exporter |
| `docker compose build` builds wrong stage | Wrong `build.target` or another Compose override file | Run `docker compose config`, check service and Dockerfile path |
| Edited `app.txt` yet test target keeps old output | Cache, build context, or unexpected command behavior | Verify context folder, command, `--progress=plain`, and cache |
| Tests pass yet release still misses artifacts | Tests did not cover runtime paths or wrong platform | Smoke test runtime image, verify files/entrypoint |
| Multi-platform build fails on runtime | Incompatible builder/target platform or binary | Check `--platform`, toolchain, native/emulation, and base image |
| Test/scan stage has secrets and release image still leaks | Mistakenly copied file, `ENV`/`ARG` baked in, or stored in cache/logs | Isolate stages, use BuildKit secrets, inspect and scan final artifact |

### 11.1. Concrete investigation workflow

1. **Read the exact command:** `docker build` or `docker buildx build`? Are `-f`, `--target`, `--platform`, `--load` set?
2. **Identify the right stage:** open the lab project's exact Dockerfile, find `FROM ... AS NAME`, and identify the final stage.
3. **Trace dependencies:** which stage does `FROM` target, where does `COPY --from` pull from, and do `RUN --mount`s read another stage?
4. **Read build logs:** `--progress=plain` distinguishes `CACHED`, skipped, and failed steps.
5. **Check output:** was the image loaded/pushed, and does `docker image inspect` show expected config?
6. **Run the image:** test CLI/HTTP, exit code, files, permissions, or healthchecks in an appropriate environment.
7. **Review CI policy:** is testing truly a gate; is the runtime stage approved and pinned by digest?

Do not wipe the entire cache or toggle multiple flags at once to hunt down a bug; that both slows builds and obscures the root cause.

## 12. Scenario exercises and self-check

### 12.1. Scenario A — Test sits before runtime

You have this Dockerfile:

```dockerfile
FROM alpine:3.21 AS build
RUN echo hello > /out.txt

FROM build AS test
RUN grep -q hello /out.txt

FROM alpine:3.21 AS runtime
COPY --from=build /out.txt /out.txt
CMD ["cat", "/out.txt"]
```

Question: When running `docker buildx build --target runtime .`, is stage `test` required to run? **No**, because runtime has no edge to test. Propose two ways for CI to ensure tests pass before release without accidentally dragging the entire test environment into the final image.

### 12.2. Scenario B — Moving debug to the bottom of the Dockerfile

A teammate appends:

```dockerfile
FROM runtime AS debug
RUN echo "debug mode enabled" > /debug.txt
```

to the end of the Dockerfile. Previously the pipeline only ran `docker build -t myapp:prod .`. Which stage becomes the default target? How can `--target runtime` prevent accidentally releasing the debug stage? Why doesn't merely changing the `:prod` tag solve stage selection?

### 12.3. Scenario C — Shared cache between test and runtime

A pipeline runs `--target test` and then `--target runtime`. Both depend on `builder`. Why can BuildKit reuse `builder` steps, yet rebuild when builder cache is cleared or code changes? Why is a cache hit insufficient to prove test commands ran on the latest changed commit if the test stage is not wired into the actual workflow?

### 12.4. Scenario D — Compose with two targets

In `compose.yaml`, service `api` uses `build.target: runtime`, and service `diagnostics` uses `build.target: debug`. Explain the difference between:

```bash
docker compose build api
docker compose --profile debug build diagnostics
docker compose run --rm api
```

Which command creates images, which runs a container, and where is the target specified? Why does `docker compose restart api` not switch an existing container from a debug image to runtime?

### 12.5. Self-check questions

1. Does `--target` select a **stage** or a **platform**?
2. When `--target` is omitted, which stage does a multi-stage Dockerfile output by default?
3. Why does naming stages with `AS` make CI/CD safer than positional indices?
4. Does `--target runtime` need to build `builder` when runtime uses `COPY --from=builder`?
5. If a `test` stage sits before runtime yet is unreferenced, must BuildKit run it?
6. How do dependency edges from `FROM` and `COPY --from` differ regarding filesystem/config inheritance?
7. How does `RUN --mount=type=bind,from=...` create a dependency without keeping the mounted file?
8. Why does building a `test` target whose `RUN` passes not imply a test container executed `CMD`?
9. How do you establish a pipeline test gate before building a release?
10. Why can `FROM test AS runtime` cause the final image to carry unnecessary tools?
11. Which objects do `docker compose build api` and `build.target: runtime` select respectively?
12. How do `--load` and `--push` differ in Buildx? When should `--push` not be used?
13. Why does a cached stage differ from a stage unreachable from the target?
14. Does selecting `--target runtime` automatically guarantee the artifact is secure and production-ready?
15. When releasing an image for AMD64 and ARM64, what parameter besides `--target` must be considered?

**Applied exercise:** Pick a small app (Java, Go, or Node.js) and design a Dockerfile with at least `builder`, `test`, `runtime`, and optionally `debug`. Write Buildx commands for each target, predict resolved dependencies, choose how to enforce tests before release, and explain how to verify the runtime image holds no build tools or secrets. Then declare `build.target: runtime` in Compose and describe the workflow for exporting and deploying by digest.

**Key takeaway:** `--target` selects **which stage result to export during an image build**. BuildKit still solves `FROM`, `COPY --from`, or `RUN --mount=...from=...` dependencies needed by the target, yet can skip unrelated stages even when they appear earlier in the Dockerfile. Select targets explicitly, implement deliberate test gates, leverage caching, and release only verified runtime artifacts.
