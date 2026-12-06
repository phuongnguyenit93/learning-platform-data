# Bind Mounts During Build and Their Lifetime Scope

When packaging an application with a Dockerfile, not every file that needs to be **read at build time** must be **copied into the image**. Source code, test suites, schemas, or input assets sometimes only serve compilation or artifact generation. BuildKit lets you bring those files into **a single `RUN` instruction** as a **temporary bind mount**, then keep only the results written **outside** the mount.

This technique differs from runtime bind mounts when starting a container with `docker run -v` or `docker compose up`. It also differs from cache mounts used to reuse data across builds. Understanding **the data source, mount destination, write permissions, and when the mount is unmounted** helps avoid Dockerfiles that produce images missing files, non-reproducible builds, or unintended data leaks.

This lesson belongs to the **BuildKit and Buildx** chapter of the Docker module. After studying it, you will be able to use `RUN --mount=type=bind`, distinguish `source`/`target`/`from`/`rw`, explain why data inside a bind mount is unavailable in the next `RUN` step, combine cache mounts when needed, and diagnose errors on local machines or CI.

## 1. What Is a Build-Time Bind Mount?

A **build-time bind mount** is how BuildKit exposes a file or directory from the **build context**, a **build stage**, an **image**, or a **named build context** into the filesystem of the environment executing a `RUN` instruction. The process running that command can read data from the mounted path without creating a `COPY` layer containing the entire source tree.

Minimal example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,source=input.txt,target=/input.txt,readonly \
    cp /input.txt /out/result.txt
CMD ["cat", "/out/result.txt"]
```

In this example:

- `input.txt` is a file in the **build context** supplied to the build command.
- `/input.txt` is where the file appears **inside the execution environment of the `RUN` instruction**.
- `readonly` explicitly confirms read-only access, which is also the default mode for build bind mounts.
- `/out/result.txt` lies **outside the mount**, so the created file becomes part of the build output.
- After `RUN` finishes, `/input.txt` **is no longer mounted** in subsequent steps and does not automatically appear in the final image.

For the build to succeed, `input.txt` must exist in the build context directory (for example, alongside the Dockerfile); then run:

```bash
docker buildx build --load -t bind-hello:1.0 .
docker run --rm bind-hello:1.0
```

`--load` is suited for a **single-platform** example to load the image into the active Docker Engine image store. Running it prints the contents of `input.txt` that were copied to `/out/result.txt`; the `/input.txt` mount itself is not stored in the image.

### Data Region Model

```mermaid
flowchart TB
    CTX["Build context: input.txt, src/"] --> BM["Temporary bind mount at /inputs"]
    STG["Build stage filesystem"] --> RUN["RUN: read /inputs, create /out/app"]
    BM --> RUN
    RUN --> LAYER["Layer result: /out/app"]
    LAYER --> NEXT["Next RUN or COPY --from"]
    BM -.->|Unmounted when RUN finishes| X["No longer present"]
```

**Key distinction:** the build stage's filesystem and changes written to its layer **do not share the same lifetime scope** as temporary mount contents. Although during a single `RUN` instruction they appear under one directory tree, BuildKit manages them separately.

## 2. Syntax of `RUN --mount=type=bind` and Meaning of Each Option

Common syntax:

```dockerfile
RUN --mount=type=bind,source=<source-path>,target=<destination-path>,readonly \
    <command>
```

| Option | Meaning | Typical values |
| --- | --- | --- |
| `type=bind` | Selects bind mount for `RUN`; for `RUN --mount`, `bind` is the default type if omitted | `type=bind` |
| `target`, `dst`, `destination` | Path **inside the build environment** where data is mounted | `target=/src`, `target=/tmp/input.json` |
| `source` | Source file/directory **within the source identified by `from`** | `source=.`, `source=src`, `source=/artifacts` |
| `from` | Build context, stage, image, or named context used as the source root; defaults to the **current build context** if omitted | `from=builder`, `from=assets` |
| `readonly` or `ro` | Permits reading only inside the mount | `readonly` |
| `rw` or `readwrite` | Permits **temporary writes during `RUN`**, though written contents are not persisted into the layer/image | `rw` |

Practical rules:

1. `target` is a **path inside the build container**, not a path on the developer's workstation.
2. When `from` is omitted, `source` resolves inside the **build context**, not an arbitrary host path outside the context.
3. When `from=builder` is set, `source` is taken from the filesystem of build stage `builder`, no longer defaulting to the context.
4. One `RUN` instruction can specify **multiple `--mount` flags**, such as a read-only bind mount for source code and two cache mounts for the compiler.
5. Do not reach for `rw` merely because a command errors on writing a file. Prefer directing artifacts you want to keep to a path **outside the mount**.

### Build Context Is Not Necessarily the Dockerfile's Directory

Example:

```bash
# Dockerfile is in docker/Dockerfile; the trailing dot is the project root context.
docker buildx build -f docker/Dockerfile --load -t sample:1.0 .
```

If the Dockerfile uses `source=src`, it reads from `src/` of **build context `.`**, not automatically from `docker/src/`. Changing `-f` only changes the build definition file, not the context root.

To supply a source outside the default context, declare a **named build context** via Buildx's supported mechanism instead of assuming `source=C:\somewhere` or `source=/home/me/secret` will arbitrarily mount from the host.

## 3. Lifetime Scope: Strictly One `RUN` Instruction

This is the most important property of a build-time bind mount:

| Point in time | Source files in the bind mount | Output files written outside the mount |
| --- | --- | --- |
| Before `RUN --mount` | Not yet mounted at `target` in the stage | Absent unless created earlier |
| During `RUN --mount` | Readable; temporarily writable if `rw` is set | Created/modified like normal files in the build stage |
| Immediately after `RUN` ends | **Mount is removed**; source data is not auto-committed into the layer | Results can be persisted in the stage's layer |
| Next `RUN` instruction | Old mount is gone unless declared again | Can read outputs created by the previous step |
| Final image / `docker run` | No build-time mount present | Outputs exist if in the final stage or copied via `COPY --from` |

Think of each `RUN --mount` as a **single-step input borrow**, not "attaching a permanent disk to the image."

### 3.1. Writing Inside vs. Outside the Mount

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'cat /src/message.txt > /out/result.txt'
```

The command reads `/src/message.txt` and creates `/out/result.txt` **outside the mount**. Assuming `/out` exists and is writable, the output file is saved in the layer.

Conversely:

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'echo generated > /src/generated.txt'
```

This fails because bind mounts default to **read-only**. Even if changed to `rw`, the command can write temporarily, yet `/src/generated.txt` **does not become persistent output**. A subsequent `RUN` cannot read files created inside the mount unless copied outside first.

### 3.2. A Mount Can Shadow Existing Target Directory Contents

Suppose a build stage already contains `/workspace/original.txt`. If a `RUN` step mounts the build context onto `/workspace`, `original.txt` becomes **temporarily invisible** because the mount shadows the target directory contents. Once the step ends and the mount is detached, the original stage contents reappear.

This is not a `COPY` bug or deleted data. It is standard Linux mount shadowing behavior. When choosing `target`, use a dedicated directory such as `/src` or `/inputs` to avoid unintentionally hiding existing stage files.

## 4. Lab 1 — Verifying Temporary Mounts, Shadowed Directories, and Retained Outputs

This lab uses `alpine:3.23` and requires only Docker Engine/Buildx capable of running Linux images, pulling base images, and executing BuildKit. Multi-line commands use POSIX/Bash shell syntax; on PowerShell, adjust line continuations or put commands on one line.

### Step 1. Create the Project Directory

```text
bind-mount-lab/
├── Dockerfile
├── .dockerignore
└── message.txt
```

Contents of `message.txt`:

```text
Xin chao tu build context!
```

Contents of `.dockerignore`:

```dockerignore
.git
*.log
tmp/
.env
.env.*
```

These rules are templates for the lab; real projects must keep files required for the build. Do not ignore `message.txt`, as this example bind-mounts it.

### Step 2. Write the Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Data already present in the stage's filesystem:
RUN mkdir -p /inputs /out \
    && printf 'original stage file\n' > /inputs/original.txt

# Mounting context at /inputs shadows original.txt during this RUN.
RUN --mount=type=bind,source=.,target=/inputs,readonly \
    sh -eu -c '\
      test -f /inputs/message.txt; \
      test ! -e /inputs/original.txt; \
      cp /inputs/message.txt /out/copied-message.txt; \
      printf "inside mount: "; cat /inputs/message.txt'

# Mount is gone; original stage contents are visible again.
RUN test -f /inputs/original.txt \
    && test ! -e /inputs/message.txt \
    && test -f /out/copied-message.txt

CMD ["cat", "/out/copied-message.txt"]
```

**Step-by-step explanation:**

- The first `RUN` creates `/inputs/original.txt` and `/out` inside the stage's layer.
- `RUN --mount` attaches the **build context** at `/inputs`. Within this step, `message.txt` is visible while `original.txt` is temporarily shadowed.
- `cp` copies the file to keep from `/inputs` to `/out`, a path **outside** the mount.
- The next `RUN` asserts that the mount is gone, `original.txt` is back, `message.txt` is no longer in `/inputs`, and `/out/copied-message.txt` persists.

### Step 3. Build and Run

From `bind-mount-lab`:

```bash
docker buildx build --progress=plain --load \
  -t bind-mount-lab:1.0 .

docker run --rm bind-mount-lab:1.0
```

Expected final output:

```text
Xin chao tu build context!
```

If any test assertion in the third `RUN` fails, the build fails immediately at that step. That is an **intentional assertion** proving mount scope.

### Step 4. Inspect the Image After Building

```bash
docker run --rm bind-mount-lab:1.0 \
  sh -c 'ls -la /inputs /out; cat /out/copied-message.txt'
```

In the final image, `/inputs` holds only the stage's own files, not `message.txt` from the context directly. `/out/copied-message.txt` exists because it was **actively copied outside the mount**.

**Takeaway:** "A bind mount does not persist into the image" **does not mean** a step cannot transfer mounted contents into the image. If `RUN` copies, extracts, compiles, or writes data outside the mount, **that output is stored**. Therefore, still assess data-leakage risks in build outputs.

## 5. Lab 2 — `rw` Allows Temporary Writes Without Creating Persistent Output

Some build tools insist on writing temporary files inside the source tree. BuildKit supports `rw` or `readwrite` on bind mounts, yet modifications inside the mount **are discarded when `RUN` ends** and **are never written back to the host build context**.

Inside the Lab 1 directory, create `Dockerfile.rw`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN mkdir -p /export

RUN --mount=type=bind,source=.,target=/source,rw \
    sh -eu -c '\
      printf "temporary\n" > /source/generated.txt; \
      test -f /source/generated.txt; \
      cp /source/message.txt /export/kept.txt'

# Temporary file in mount is gone in the next RUN.
RUN test ! -e /source/generated.txt \
    && test -s /export/kept.txt

CMD ["cat", "/export/kept.txt"]
```

Build:

```bash
docker buildx build --progress=plain --load \
  -f Dockerfile.rw -t bind-mount-rw-lab:1.0 .

docker run --rm bind-mount-rw-lab:1.0
```

Observations:

- Inside `RUN --mount`, `/source/generated.txt` exists because the mount specifies `rw`.
- In the next `RUN`, that file **does not exist**. Creating `/source/generated.txt` does not turn it into an image layer.
- `/export/kept.txt` **exists**, because it was written outside the mount.
- In the host project directory, you will not see a new `generated.txt` written back by BuildKit from `rw`. This is not a bidirectional runtime bind mount to the host.

When using `rw`, distinguish **successfully writing a file while the command runs** from **retaining a file as build output**. For compilers with an output directory flag, it is usually cleaner and safer to keep the source read-only and direct output to `/out`.

**Do not use `rw` to store dependencies, package caches, or reusable artifacts.** Those belong in layer outputs, cache mounts, or dedicated artifact exporters.

## 6. Lab 3 — Using a Source Mount to Compile Go Without COPYing the Whole Project

A classic real-world use case is providing source code as a **temporary input** to a compiler, then putting only the compiled binary into the runtime image. This lab uses Go because it compiles a small standalone executable easily.

### Step 1. Prepare the Go Project

```text
go-bind-demo/
├── Dockerfile
├── go.mod
├── main.go
└── .dockerignore
```

File `go.mod`:

```go
module example.com/go-bind-demo

go 1.25
```

File `main.go`:

```go
package main

import "fmt"

func main() {
    fmt.Println("BuildKit bind mount: hello")
}
```

File `.dockerignore`:

```dockerignore
.git
*.log
tmp/
bin/
.env
.env.*
```

### Step 2. Create the Dockerfile Using a Bind Mount

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build

WORKDIR /work
RUN mkdir -p /out

# Source code is present only during this RUN.
RUN --mount=type=bind,source=.,target=/src,readonly \
    --mount=type=cache,target=/root/.cache/go-build \
    sh -eu -c 'cd /src && CGO_ENABLED=0 go build -trimpath -o /out/hello .'

# Final stage carries neither Go toolchain nor source tree.
FROM scratch
COPY --from=build /out/hello /hello
ENTRYPOINT ["/hello"]
```

**Why does this work?**

1. BuildKit temporarily exposes `main.go` and `go.mod` from the context at `/src` in stage `build`.
2. The compiler runs inside `/src` but writes the binary to `/out/hello`, **outside the bind mount**.
3. `/out/hello` remains in the build stage filesystem after `RUN` completes.
4. `COPY --from=build` copies **the compiled binary** into the final `scratch` image.
5. The runtime image **does not contain the full source tree** simply because the compiler read it via a bind mount.

Here `--mount=type=cache,target=/root/.cache/go-build` is a **different mount type**, preserving compiler cache across builds; it **does not alter the lifetime** of the source bind mount. This program has no external dependencies, so a Go module cache mount is unnecessary in the basic example.

### Step 3. Build and Run

```bash
docker buildx build --progress=plain --load \
  -t go-bind-demo:1.0 .

docker run --rm go-bind-demo:1.0
```

Expected output:

```text
BuildKit bind mount: hello
```

### Step 4. Inspecting the Final Image

A `scratch` image has no shell, so `docker run go-bind-demo:1.0 sh` or `docker exec ... ls` **is not a valid inspection method**. Instead inspect metadata and history:

```bash
docker image inspect \
  --format 'OS={{.Os}} ARCH={{.Architecture}} CMD={{json .Config.Cmd}}' \
  go-bind-demo:1.0

docker image history go-bind-demo:1.0
```

These commands show metadata and build history; to inspect exact filesystem contents, use a dedicated image inspection tool or pipeline tests. For this demo program, running it successfully and having `COPY --from=build /out/hello` in the Dockerfile shows the binary reached the final stage.

**Multi-architecture note:** the example builds for the builder's default platform. To publish both `linux/amd64` and `linux/arm64`, configure Buildx and Go compilation using `TARGETOS`/`TARGETARCH`, then test each variant. Bind mounts **do not automatically solve** CPU architecture differences.

## 7. Bind Mount vs. `COPY`: Which Should You Choose?

`COPY` and bind mounts express two different intents:

| Criterion | `COPY`/`ADD` in Dockerfile | `RUN --mount=type=bind` |
| --- | --- | --- |
| Purpose | **Add data into the stage's filesystem** | **Temporarily read data inside one `RUN`** |
| Lifetime scope | Copied files remain in later steps and corresponding layers | Mount vanishes immediately after `RUN` |
| Data in cache/layers | Inputs enter snapshots/layers per build design | Mount contents **do not auto-become layers**; only outputs outside the mount persist |
| Use when | Files are needed at runtime or across multiple build steps | Files are only input to a single operation |
| Source file changes | Can invalidate the `COPY` step and downstream steps | Can invalidate the `RUN` step using the mount |
| Risks | Broad `COPY` easily pulls extra files/secrets into image | `RUN` can still **intentionally or accidentally** copy secrets outside the mount |
| Writes back to host? | No | No, not even with `rw` in a build-time bind mount |

### When `COPY` Fits Better

```dockerfile
FROM alpine:3.23
WORKDIR /app
COPY config.yml ./config.yml
CMD ["cat", "/app/config.yml"]
```

If the application actually needs `config.yml` when running, the file must exist in the image or be supplied via a runtime mount/config. A build-time-only bind mount in `RUN` **does not satisfy** runtime file reads.

### When a Bind Mount Fits Better

```dockerfile
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,source=source.txt,target=/tmp/source.txt,readonly \
    sh -c 'tr "[:lower:]" "[:upper:]" < /tmp/source.txt > /out/upper.txt'
CMD ["cat", "/out/upper.txt"]
```

`source.txt` is only needed for transformation. The image only needs `/out/upper.txt`. Using a bind mount avoids copying the source file into a layer merely to run a single processing step.

### No Guarantee That "Bind Mount Is Always Faster"

Bind mounts can **reduce intermediate data in layers/caches** and help with large source trees, yet build time still depends on context transfer, network to a remote builder, filesystem performance, the compiler, and caching in other steps. When mounting a tiny file or doing a trivial build, the difference may be negligible.

Optimize around clear goals: **keep unnecessary sources out of images/caches**, avoid redundant work, and improve reproducibility—not blindly replacing every `COPY` with a bind mount.

## 8. Cache Impact When Mounted Files Change

A common misconception is that because bind-mounted files are temporary and excluded from layers, **modifying them does not affect caching**. In reality, BuildKit evaluates inputs of `RUN --mount=type=bind` when deciding whether cached results can be reused.

Example:

```dockerfile
RUN --mount=type=bind,source=src,target=/src,readonly \
    sh -c 'my-compiler /src/main.src -o /out/app'
```

If relevant input files change, old results are stale and the build step must re-run. This is **correct** behavior: otherwise the image would risk shipping a binary out of sync with the updated source.

| Situation | Reasonable expectation | Note |
| --- | --- | --- |
| Rebuild with identical Dockerfile and inputs while cache exists | `RUN` can report `CACHED` | No need to re-mount/recompile when a valid cache result exists |
| Modify content of a file used by the bind mount | Dependent step must recompute | Verify with `--progress=plain` |
| Modify a file outside context or excluded by `.dockerignore` | Does not enter normal context mount | If build depends on it, provide via an appropriate context |
| Change build argument affecting compiler | May cause cache miss on steps using the arg | Declare variables and dependencies explicitly |
| Switch builder or fresh CI runner without cache | Re-runs even with unchanged files | Cache is an optimization, not mandatory logic |
| Pass `--no-cache` | Forces bypassing normal instruction cache | Useful when investigating, not for routine optimization |

For `RUN` with bind mounts, Docker calculates checksums over relevant metadata of participating files. **Changing mtime alone does not necessarily bust cache**; change actual file contents when testing invalidation.

### Observing with Buildx

```bash
docker buildx build --progress=plain --load -t bind-mount-lab:1.0 .
```

Run it a second time with unchanged inputs, then edit `message.txt` and rebuild. Observe:

- The second run can display `CACHED` for the `RUN --mount` step.
- After editing `message.txt`, the step reading the source re-executes and `/out/copied-message.txt` updates.
- Steps independent of the change can continue hitting cache.

**Do not treat a `CACHED` line as proof that the compiler re-ran.** A cache hit means BuildKit reused an existing result; to check artifacts, run the image or compare output contents.

## 9. `.dockerignore` and Build Context Boundaries

A bind mount from the build context sees only what BuildKit receives through the context mechanism. A file excluded by `.dockerignore` **will not appear** in the mount simply because it exists on the developer's disk.

Example:

```dockerignore
.git
node_modules
.env
.env.*
*.log
tmp/
```

If a Dockerfile asks for:

```dockerfile
RUN --mount=type=bind,source=.env,target=/run/input.env,readonly \
    cat /run/input.env
```

The command will fail because `.env` **is not in the build context**, having been ignored. Still, **never remove the ignore rule and bind-mount a secret with `type=bind` just to fix the error**. If the file holds secrets, use `type=secret` with Buildx's secret mechanism.

### Build Context vs. Arbitrary Host Paths

The command:

```bash
docker buildx build -f docker/Dockerfile .
```

sets the root context to `.`. Even though the Dockerfile lives in `docker/`, `source=src` still resolves from the **context root**, not the Dockerfile's directory. With a remote builder, the context is transmitted to the builder over a separate channel; a build mount **is not simply opening an arbitrary absolute directory on the CLI host**.

Some sources can be Git contexts, named contexts, or images/stages. When debugging source paths, confirm the **context type** and what the builder can actually access.

## 10. Mounting from a Build Stage and Named Build Context

`from` extends this technique beyond the default context. It lets you mount **artifacts from an earlier stage** or a **named context** as temporary inputs.

### 10.1. Mounting from a Stage That Produced Artifacts

Self-contained example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS generator
RUN mkdir -p /artifacts \
    && printf 'release=1.0\n' > /artifacts/build-info.txt

FROM alpine:3.23 AS final
RUN mkdir -p /result
RUN --mount=type=bind,from=generator,source=/artifacts,target=/inputs,readonly \
    cp /inputs/build-info.txt /result/build-info.txt
CMD ["cat", "/result/build-info.txt"]
```

Here `source=/artifacts` comes from stage `generator`. In stage `final`, files appear at `/inputs` **only while `RUN` executes**; `/result/build-info.txt` persists because it was copied outside the mount.

**Comparing with `COPY --from=generator`:** if the goal is simply copying `build-info.txt` into the final image, `COPY --from=generator /artifacts/build-info.txt /result/build-info.txt` is simpler. Bind mounts shine when you need to read lots of data from an earlier stage to **produce another artifact** without baking all those inputs into a filesystem layer.

### 10.2. Mounting from a Named Build Context

Suppose a project has two directories:

```text
project/
├── Dockerfile
├── source.txt
└── resources/
    └── settings.txt
```

`Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN mkdir -p /out
RUN --mount=type=bind,from=resources,source=.,target=/resources,readonly \
    cp /resources/settings.txt /out/settings.txt
CMD ["cat", "/out/settings.txt"]
```

Invoke Buildx from `project/`:

```bash
docker buildx build \
  --build-context resources=./resources \
  --progress=plain --load \
  -t named-context-demo:1.0 .

docker run --rm named-context-demo:1.0
```

`resources` is a **declared Buildx context name**, not a Docker volume or Docker Compose service. This explicitly passes additional sources rather than relying on undeclared paths outside the build context.

**Note:** once named context `resources` is passed, `source=.` in the example resolves **inside that context**. Without `--build-context resources=...`, Docker will not recognize `resources` as a named context and the build may fail or try resolving the name via another mechanism; declare sources explicitly.

## 11. Comparing BuildKit `RUN --mount` Types

The name `mount` can be confusing because BuildKit supports several distinct types.

| Type | Primary purpose | Data lifetime | Writable by default? |
| --- | --- | --- | --- |
| `type=bind` | Let `RUN` read files from context/stage/image | Present only for one `RUN`; source data **not committed** | **No**, read-only by default; `rw` writes temporarily only |
| `type=cache` | Store package/compiler cache across builds | Cache retained and shared across builds by builder; can be evicted | **Yes**, subject to `sharing`/permissions |
| `type=tmpfs` | Temporary in-memory area for one `RUN` | Vanishes after step, not in layer | Typically writable, subject to config/permissions |
| `type=secret` | Supply secret file/env var to a build step | Temporary for step, not auto-baked into image | Usually a read source for secrets |
| `type=ssh` | Let build step use SSH agent/keys more safely | Auth socket/connectivity during step | Depends on SSH mount mechanism |

### How Does a Bind Mount Differ from a Cache Mount?

```dockerfile
RUN --mount=type=bind,source=.,target=/src,readonly \
    --mount=type=cache,target=/root/.cache/go-build \
    sh -c 'cd /src && go build -o /out/app .'
```

In the same command:

- `/src` is **temporary source input** from the context.
- `/root/.cache/go-build` is the **compiler cache** reusable by the builder, not final artifact release storage.
- `/out/app` is the **actual output** to persist in the stage filesystem.

If the compiler cache is pruned, the build must still succeed cleanly from valid source and dependencies. Never treat cached data as a mandatory input for correctness.

### How Does a Bind Mount Differ from a Secret Mount?

Avoid:

```dockerfile
# NOT recommended for files containing tokens:
RUN --mount=type=bind,source=.npmrc,target=/root/.npmrc,readonly \
    npm ci
```

To read that file, authors often have to include `.npmrc` in the build context, increasing the risk of accidental exposure. Use BuildKit secrets instead:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

Build example when a secret file exists on the CLI host:

```bash
docker buildx build \
  --secret id=npmrc,src=.npmrc \
  --progress=plain --load -t app-with-private-deps:1.0 .
```

You still need valid `package.json`/`package-lock.json` in the context for the example. Secret mounts prevent secrets from **being auto-saved** into layers; however, an unsafe `RUN` command can still deliberately print a secret to logs or write it outside the mount. Protect logging, outputs, and builder access.

## 12. Build-Time Bind Mount vs. Container Runtime Bind Mount

Both syntaxes contain `bind`, yet **do not share the same lifecycle**:

```dockerfile
# Bind mount during BUILD:
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'ls -la /src'
```

```bash
# Bind mount when container is CREATED and RUNNING (e.g., Linux host):
docker run --rm \
  --mount type=bind,src=/absolute/path/on/host,dst=/workspace \
  alpine:3.23 sh -c 'ls -la /workspace'
```

| Aspect | Bind mount in Dockerfile `RUN` | Bind mount in `docker run`/Compose |
| --- | --- | --- |
| Timing | **Image build** | **Container creation and runtime** |
| Source | BuildKit context/stage/image/named context | Host path mounted by runtime/daemon or equivalent mechanism |
| Lifetime | **One `RUN` instruction** | Attached per container config while container exists/runs |
| Default write mode | **Read-only** | Runtime bind mounts are typically **read/write** unless `readonly` is set |
| Data written in mount | `rw` permits temporary writes, discarded after `RUN` | Writing to bind mount can alter host files and persist after container removal |
| Present in image after build? | **No** unless data was written outside mount | Runtime mounts do not modify the base image |
| Where configured? | Dockerfile `RUN --mount` and Buildx/context flags | `docker run --mount`, `-v`, or Compose `services.*.volumes` |

### Compose: `build.context` Is Not `services.*.volumes`

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    image: bind-mount-lab:1.0
    volumes:
      - ./runtime-data:/data
```

`build.context` defines **build-time inputs**; `RUN --mount=type=bind` inside the Dockerfile reads from that context. Service `volumes` are **runtime mounts**, attached only when the service container is created and started, and do not appear when `docker compose build` runs the Dockerfile.

Illustrative commands:

```bash
docker compose build
docker compose run --rm app
```

If the Dockerfile needs `/data/config.json` during the build step, it cannot read it from `services.app.volumes`. Supply the needed data via build context, named context, or an appropriate secret. Do not expect runtime volumes to bypass build scope.

## 13. Common Errors When Using Build Bind Mounts

### Quick Inspection Procedure

1. Identify the **build command** and trailing context; check which directory `docker buildx build ... .` uses as context.
2. Check which source `source` resolves against: default build context or `from=stage/named-context`.
3. Check whether `.dockerignore` excludes the file to mount.
4. Check `target` as a path inside the stage and whether it shadows an existing directory.
5. Check whether the command needs **read** or **write** access; bind mounts default to read-only.
6. Verify outputs are written **outside the mount** for subsequent steps.
7. Build with `--progress=plain` to view failing steps; if skipped by cache, investigate deliberately instead of making random edits.

| Symptom | Likely cause | How to resolve |
| --- | --- | --- |
| Build reports `source` not found | File outside context, wrong relative path, or excluded by `.dockerignore` | Verify context, relative path, and ignore rules |
| `/src/file.go` visible in one `RUN`, missing in next | Mount lives only **for a single `RUN`** | Re-declare the mount or write **required output** outside the mount |
| `Read-only file system` when compiler writes under `/src` | Bind mount defaults to `ro` | Direct output to `/out`; use `rw` only if temporary writes are intended |
| Used `rw` yet generated file disappeared | Writes inside mount are discarded when `RUN` ends | Copy artifacts outside the mount **within that same `RUN`** |
| Pre-existing file at `target` suddenly "disappeared" | Bind mount temporarily **shadowed target directory contents** | Use a separate mount destination; re-check after `RUN` |
| Source files missing in runtime image | Bind mount is not `COPY` | `COPY` runtime-needed files or copy outputs from the build stage |
| Source mounted yet wrong version built | Cache, `ARG`, or compiler used stale artifacts | Check `--progress=plain`, inputs, cache keys, and actual outputs |
| Works locally but CI misses files | CI has different context, ignore rules, or named contexts | Pass `--build-context` properly, verify runner sources |
| Files in `services.*.volumes` invisible in Dockerfile | Confused runtime bind mount with build context | Use build context or appropriate BuildKit mounts |
| Trying to read arbitrary host path via `source=/host/path` | `source` does not grant arbitrary host filesystem access | Use named build context or secret intentionally |
| Using bind mount to pass tokens | Sensitive data enters context/outputs uncontrollably | Switch to `type=secret` or `type=ssh` |
| Build shows `CACHED` when expecting recompile | Cached `RUN` result was reused | Verify inputs actually changed; use `--no-cache` purposefully when testing |

### Diagnosing "File Missing After Build"

Incorrect example:

```dockerfile
FROM alpine:3.23
RUN --mount=type=bind,source=src,target=/src,readonly \
    sh -c 'ls -la /src'
CMD ["cat", "/src/config.txt"]
```

`RUN` sees `/src` so the build succeeds; at container runtime, `/src/config.txt` may be absent because the mount detached. Fixes depend on intent:

- If the app **needs the file at runtime**, use `COPY src/config.txt /app/config.txt` or an appropriate runtime mount.
- If only **a derived artifact** is needed, create the output outside the mount in `RUN` and keep that output.
- For **runtime secrets**, never bake them into the image; use a secret manager or appropriate secret mount at deployment.

### Error from Assuming `rw` Writes Back to the Developer Machine

`RUN --mount=type=bind,...,rw` is not `docker run -v path:path`. Never build pipelines expecting the in-build compiler to populate `dist/` directly on the developer's machine via `rw`. To **export artifacts back to the host** from Buildx, use the appropriate output exporter:

```bash
# Example Buildx exporting final stage filesystem to a host directory.
# Use only if the Dockerfile/final stage contains artifacts meant for export.
docker buildx build --output type=local,dest=./exported .
```

`--output type=local` writes the build result filesystem to the target directory supported by the CLI/builder; that is an **export feature**, not a side effect of bind mounts. In multi-stage Dockerfiles, create a dedicated export stage and pass `--target` to avoid exporting an entire runtime OS filesystem unnecessarily.

## 14. Reproducibility, Security, and Performance in CI/CD

### 14.1. Declare All Inputs Explicitly

For reproducible builds, specify **context**, **source files**, **base images**, **tool configurations**, and **platforms**. When using named contexts, record paths/repositories/commits in the pipeline or build config so others can rerun reliably.

BuildKit cannot guarantee identical output if a compiler downloads unpinned data from the Internet, if dependencies shift unpredictably, or if the build depends on undeclared external state.

### 14.2. Do Not Treat Bind Mounts as Secret Protection

Having a file present for only one `RUN` does not guarantee safety. A build command can:

- Read file contents and write them directly into outputs outside the mount.
- Print contents to stdout/stderr in build logs.
- Persist data into artifacts, caches, or reports if carelessly designed.

Therefore, use `type=secret`, `type=ssh`, CI access controls, and proper log policies when handling credentials. Avoid putting secrets into the build context or placing tokens in Dockerfiles/`ARG`.

### 14.3. Measuring Effectiveness via Cache Hit/Miss and Artifacts

A practical verification check:

1. Run an initial build with `docker buildx build --progress=plain --load ...` and record executed steps.
2. Rebuild with unchanged inputs; observe cache hits.
3. Modify a **bind-mounted** file and rebuild; verify outputs update accordingly.
4. Compare image/builder cache between `COPY . .` and `RUN --mount`, confirming source files do not remain in the final artifact.
5. Run image smoke tests to ensure cache optimizations did not drop required runtime files.

**Avoid clearing all builder caches unnecessarily during testing.** Build cache is a shared resource and wiping it affects other pipelines. To test cold builds, use a dedicated test builder or authorized sandbox.

### 14.4. Never Claim "Mount Transfers Zero Data"

Context sources still must be accessed/transmitted to the builder via BuildKit's build context protocol. Using a bind mount avoids creating a layer snapshot containing the source, yet **it does not eliminate** transferring or accessing input data during the build.

`.dockerignore`, narrow build contexts, and restricting builder permissions remain essential for minimizing unwanted files, transfer times, and attack surfaces.

## 15. Checklist Before Choosing a Bind Mount in a Build Step

Before deciding to use `RUN --mount=type=bind`, answer:

- **Is the file needed in only one processing step?** If yes, a bind mount usually fits well.
- **Do later steps or runtime need the original file?** If yes, use `COPY` or generate a persistent artifact in the stage.
- **Where does the compiler write output?** Prefer **outside** the bind mount's `target`.
- **Which source holds the file?** Root context, stage, image, or named context; verify `from`/`source`.
- **Does `.dockerignore` exclude the file?** If so, fix the source legitimately rather than un-ignoring secrets.
- **Does `target` shadow existing data?** Use a dedicated directory wherever possible.
- **Am I confusing `rw` with persistent writes?** Writing to a build-time bind mount is strictly temporary.
- **Does it contain credentials?** Switch to secret/SSH mounts and protect logs.
- **Was caching verified properly?** Edit inputs and inspect real outputs instead of guessing.
- **Does the build run on CI/remote builders?** Declare contexts and paths independently of local workstation assumptions.

## 16. Self-Check Questions and Exercises

**Question 1.** How does `RUN --mount=type=bind` differ from `COPY` in terms of data lifetime scope?

**Question 2.** A Dockerfile has `RUN --mount=type=bind,source=src,target=/src ls /src`. Can the very next `RUN` instruction read `/src` by default? Why or why not?

**Question 3.** A compiler reads `/src/main.go` via a bind mount, writes the binary to `/src/bin/app`, and the build finishes. Will the binary appear in the image? What needs to change?

**Question 4.** What does `rw` on a build bind mount permit? Why is it different from a runtime bind mount `docker run -v`?

**Question 5.** A stage contains `/workspace/old.txt`. Inside one `RUN`, you mount the context onto `/workspace` and `old.txt` disappears from view. Was the file deleted from the layer?

**Question 6.** A project has its Dockerfile at `docker/Dockerfile` and builds with `-f docker/Dockerfile .`. Where does `source=src` pull data from?

**Question 7.** Why does using a bind mount not automatically persist compiler and package caches across builds? Which mount type serves that goal?

**Question 8.** `.env` is ignored. Should you un-ignore it and use `RUN --mount=type=bind,source=.env,...` to install private packages?

**Question 9.** A bind-mounted source file changes contents. Will BuildKit keep reusing the old cached result regardless? How do you verify?

**Question 10.** In Compose, `services.app.volumes` maps `./code:/app`. Does `docker compose build` automatically mount it inside `RUN`?

**Question 11.** How can you temporarily mount a file from **stage `generator`** into stage `final` without `COPY`ing the whole stage?

**Question 12.** Explain how to build an image from Go source via a bind mount while keeping only the executable in the final image, and explain why that artifact survives after the mount disappears.

### Answer Hints

1. `COPY` stores files into the stage's filesystem; a build bind mount only exposes files for **one `RUN` instruction** without creating a source-containing layer.
2. **No.** The mount is removed when `RUN` finishes. Re-declare the mount or use an output written outside the mount.
3. **You should not expect it to.** Output lives inside the bind mount and is discarded. Write the binary to `/out/app` outside the mount, then `COPY --from` into the final stage.
4. `rw` allows **temporary writes during `RUN`**; changes are discarded afterward and do not write back to the host context. Runtime bind mounts can persistently modify host files.
5. **No.** The mount temporarily shadows stage contents; once detached, the original file reappears if unchanged.
6. From `src/` inside **build context `.`**, usually the project root where the context resides, not automatically `docker/src/`.
7. Source bind mounts are not cache mounts. Use `type=cache` for compiler/package caches, keeping in mind caches may be evicted.
8. **No.** Use `type=secret` or `type=ssh`, keep sensitive data out of context, and protect logs.
9. Changes to relevant inputs can **invalidate** the cached step using the mount. Use `--progress=plain`, edit real file contents, and verify output.
10. **No.** Service `volumes` apply when running containers; builds must use `build.context`, named contexts, or appropriate BuildKit mounts.
11. Use `RUN --mount=type=bind,from=generator,source=/path,target=/input,readonly ...` and write outputs outside `/input`.
12. Use a Go builder stage running the compiler with a source bind mount at `/src` and output at `/out/app`; the final stage does `COPY --from=build /out/app /app`. Outputs outside the mount are committed to the stage, whereas the source is not.

## Official References

- [Docker Docs — Dockerfile reference, RUN --mount=type=bind](https://docs.docker.com/reference/dockerfile/#run---mounttypebind): syntax, `source`/`target`/`from`, and `rw`.
- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): temporary bind mounts, layer/cache effects, and comparison with cache mounts.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cache key computation for `COPY` and `RUN` with bind mounts.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): root context, named contexts, and supplying data to builders.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating compile stages from runtime images.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): using `type=secret` or `type=ssh` instead of bind-mounting credentials.
- [Docker Docs — Bind mounts at runtime](https://docs.docker.com/engine/storage/bind-mounts/): distinguishing runtime mounts and host filesystem read/write permissions.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--build-context`, `--progress`, `--output`, and `--load`.

**Key takeaway:** `RUN --mount=type=bind` is a way to **borrow source files for exactly one build step**, **read-only** by default. The mount is not retained in the image or subsequent steps; even `rw` writes are temporary. To keep an artifact, write it **outside the mount path**, then transfer it across stages with `COPY --from` as needed. Separating build-time bind mounts from cache mounts, secret mounts, and runtime bind mounts is essential for writing correct Dockerfiles, optimizing BuildKit, and operating reliably.
