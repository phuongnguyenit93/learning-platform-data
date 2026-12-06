# Cache Producing Unexpected Results or Appearing to Hide Changes

You just edited source code, ran `docker build` or `docker compose up -d`, yet HTTP responses still return the old version. Or you rotated a token to fetch dependencies, the build reported success, yet no fresh network request happened. Sometimes learners repeatedly run `docker system prune -a` to "clear cache," when the real cause is **building the wrong directory**, **not recreating the container**, **a volume masking image contents**, or **the application caching data itself**.

Docker has **multiple state-caching layers**. Not every layer is BuildKit cache, and not every source edit should force every instruction in a Dockerfile to re-run. To troubleshoot safely, identify **at which layer the stale value appears** before invalidating caches or deleting any resources.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of the Docker module, connecting Dockerfiles, images/layers, BuildKit/buildx, Docker Compose, volumes, container lifecycle, CI/CD, and supply-chain security. It covers cache invalidation rules, stale-vs-new illusions, an evidence-driven inspection workflow, and a **complete Alpine/BusyBox lab** requiring no private registry, secrets, or bulk cache deletion.

> **Scope:** Examples use Docker Engine with BuildKit, Docker Compose v2, and a Bash/Linux/macOS/WSL terminal. Practice inside a new directory using image `cache-trace-lab:local` and project `cache-trace-lab`. **Never run `docker builder prune`, `docker buildx prune`, `docker system prune`, or `docker volume prune` on a shared host to hunt cache bugs.** Cache-bypass flags are *scoped diagnostic tools*, not default build policies.

## 1. Ask the Right Question: Which Layer Shows "Old" Data?

A standard deployment pipeline spans several independent steps:

```mermaid
flowchart LR
    SRC["Source code on host<br/>right commit and files?"] --> CTX["Build context<br/>.dockerignore, -f, COPY"]
    CTX --> BK["BuildKit builder<br/>per-instruction cache"]
    BK --> IMG["Resulting image<br/>ID / digest / tag"]
    IMG --> CTR["Created container<br/>from which image ID?"]
    CTR --> FS["Actual filesystem<br/>bind/volume/tmpfs mounts"]
    FS --> APP["Application process<br/>runtime config/cache"]
    APP --> CLIENT["HTTP client / proxy<br/>CDN/browser cache"]
```

Any stage can create the illusion that "Docker ignored my changes":

| Where data becomes stale | Common symptom | First check |
| --- | --- | --- |
| **Source/working directory** | Edited file in folder A, build context is folder B | `pwd`, `git rev-parse HEAD` (if Git), `build.context` path |
| **Build context / `.dockerignore`** | Edited file missing from built image | `.dockerignore`, `COPY`, trailing context path of build command |
| **Build cache** | `RUN` does not re-execute when external data changed | Build log `CACHED`, Dockerfile instruction/parent layer |
| **Base image** | Rebuild still carries old OS/JDK/packages | `FROM`, `--pull`, base image tag/digest |
| **Image output** | Build succeeds yet another CLI doesn't see new image | Selected Buildx builder, `--load`/`--push`, image ID |
| **Old container** | New image exists, process still runs old build | Container `.Image` in `docker inspect`, recreate |
| **Volume / bind mount** | Image is right yet files inside container are old | `docker inspect .Mounts`, `ls/cat` actual files |
| **Application/runtime cache** | Files changed yet web still serves stale responses | App logs, compiled artifacts, reload behavior, Redis/in-memory cache |
| **Client/CDN/proxy cache** | Direct internal call is right, browser is stale | `Cache-Control`, `ETag`, reverse proxy, CDN invalidation |

**Never blame BuildKit solely from seeing "still the old version."** Source changes may have passed through BuildKit cleanly and stopped at another image, another container, or behind a masking volume.

### 1.1. Strongest Signal: Compare IDs Across Every Layer

- **Source revision/hash** identifies the exact content intended to be built.
- **Build context** determines which files reach the builder.
- **Image ID** identifies the local artifact on the Docker daemon; **registry digest** references the distributed artifact.
- **Container image ID** (`.Image` in `docker inspect`) reveals which image created the container, independent of any tag later reassigned to a newer image.
- **Mount source/destination** shows the actual filesystem the container reads.
- **App version/health endpoint** confirms which version the running process serves.

**Sharing the same tag does not prove the same image.** `myapp:dev` can be re-pointed to a new image while the old container remains bound to the previous image ID.

## 2. How Does BuildKit Caching Work?

BuildKit parses a Dockerfile into a graph of build steps. For each step, it checks whether a matching cached result exists and can be reused. On a cache hit, the builder reuses the result instead of executing the command; on a cache miss, the step runs and may invalidate dependent downstream steps.

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
RUN apk add --no-cache curl
COPY requirements.txt /app/requirements.txt
RUN echo "resolve application requirements"
COPY src/ /app/src/
```

Editing a file in `src/` invalidates `COPY src/` and steps after it; it **does not necessarily** re-run the earlier `apk add`. That is **correct** caching, accelerating builds.

### 2.1. Cache Rules by Instruction Type

| Dockerfile instruction / dependency | What does the builder check for cache? | Common diagnostic pitfall |
| --- | --- | --- |
| `FROM` | Base image resolved/cached in builder, content/reference | Base tag remains stale without pull/re-resolution as expected |
| `RUN echo ...` | Instruction, build inputs, parent state, and related conditions | Command does not re-run when system clock/date or web API changes |
| `RUN apt-get update` | Does not query whether upstream package mirror changed | Assuming rebuild always refreshes package index |
| `COPY`, `ADD` | Checksum over metadata/contents of referenced input files | Edited file was ignored or outside instruction source |
| `RUN --mount=type=bind` | File metadata/checksum of relevant mount inputs | Files with only `mtime` changed may still hit cache |
| `RUN --mount=type=secret` | Secret ID, mount properties, instruction; **not secret contents** | Token rotated yet dependency fetch step stays cached |
| `RUN --mount=type=cache` | Cache directory is separately reused storage, not an output artifact | Stale data inside npm/Maven cache can still be read |
| `ARG` | Value when used in the build graph can affect cache | Changing an `ARG` unused by an instruction leaves output unchanged |

Docker Docs confirms **modification time (`mtime`) is excluded from cache checksums** for `COPY`/`ADD` and `RUN` bind mounts. Therefore `touch file` is not a reliable way to invalidate cache. Only changes to **tracked content/metadata** matter; do not infer cache behavior from `mtime`.

### 2.2. `RUN` Does Not Know External Data Changed

Illustrative example:

```dockerfile
FROM alpine:3.21
RUN date -u +"%Y-%m-%dT%H:%M:%SZ" > /built-at.txt
```

Build 1 runs `date`. Build 2, if Dockerfile, base, and inputs match cache, **can reuse Build 1's timestamp output**. BuildKit does not include "current wall clock" in the cache key for `RUN date`.

Similarly:

```dockerfile
# Not a reliable way to refresh packages on every build.
RUN apk update && apk add curl
```

If the layer hits cache, the command never contacts the package repository. Conversely, forcing it to re-run daily makes **results non-reproducible** as upstream repos shift. Production pipelines should govern base images, package versions, lockfiles, and patch cadences rather than just turning off cache.

### 2.3. An Earlier Cache Miss Cascades to Dependent Steps

```mermaid
flowchart TD
    A["FROM base"] --> B["RUN install dependencies"]
    B --> C["COPY manifest / lockfile"]
    C --> D["RUN resolve dependencies"]
    D --> E["COPY source"]
    E --> F["RUN compile"]
    C -. "Manifest changed" .-> G["C, D, E, F must re-evaluate"]
    E -. "Source changed" .-> H["E, F must re-evaluate<br/>B and D can stay cached"]
```

Ordering stable instructions before frequently changing ones speeds builds, provided **every meaningful input** is declared in the Dockerfile/build graph. Never "optimize caching" by omitting critical config files or lockfiles from dependency inputs.

## 3. Things That Do NOT Automatically Invalidate Cache

### 3.1. Changing Only `mtime`

```bash
# Example check in a lab directory with source files.
touch message.txt
```

Merely running `touch` to update timestamps does not force `COPY message.txt` to cache-miss. To prove a source changed, change its **content** and inspect the built image instead of relying on file timestamps.

### 3.2. Changing Network Resources or Package Indexes

```dockerfile
# ANTI-PATTERN if you expect automatic updates from a mutable URL.
RUN wget -qO /app/data.json https://example.invalid/latest-data.json
```

When Dockerfile/inputs stay unchanged, builds can keep yesterday's cached download. If external data belongs in the artifact, **pin versions/checksums** and update deliberately, or pass a **non-sensitive** cache-bust parameter. Never rely on `latest` labels for immutability.

### 3.3. Changing a Build Secret's Value

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG DEPENDENCY_REV=rev1
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; printf "%s\n" "$DEPENDENCY_REV" >/dependency-revision.txt'
```

Secret mount contents are **excluded from the cache checksum**: rotating a credential can still hit cache. `DEPENDENCY_REV` above is a **public/non-sensitive revision** controlling rebuilds. Never put tokens, secret hashes, or credentials into `ARG`, since `ARG` can appear in image history/provenance.

To verify a rotated credential works, force that step to execute and test the request against the target system in an authorized environment; a cache hit does not prove the new token is valid.

### 3.4. Editing Files Outside the Build Context or Excluded by `.dockerignore`

Common cases:

- `docker build -f docker/Dockerfile ./backend` uses **`./backend` as context**, not the whole repo just because the Dockerfile lives in `docker/`.
- Files excluded by `.dockerignore` are omitted from normal build context, so `COPY . .` will not bring them into the image.
- A Dockerfile stage only runs `COPY src/main`; editing files outside `src/main` will not invalidate that step.
- A CI job checks out a different commit than the one the developer just edited; BuildKit receives a completely valid context for the wrong revision.
- A Dockerfile-specific ignore file may have different rules from the root `.dockerignore`; inspect the **exact** ignore file applied to the build.

**Never use `--no-cache` to fix a wrong `build.context` or `.dockerignore`.** If the source never entered the context, rebuilding a hundred times still omits the file.

## 4. Distinguish Three Types of Cache in BuildKit

| Mechanism | What does it hold? | When is it reused? | Why does it yield "old" results? |
| --- | --- | --- | --- |
| **Layer/graph cache** | Outputs of Dockerfile instructions | Matching cache key | `RUN` skipped; build-time file retains old output |
| **`RUN --mount=type=cache`** | Tool cache directory (npm, Maven, pip, apt, compiler) | Across steps/builds on the same builder by cache ID/target/policy | Tool reads stale index/artifact from reused folder |
| **External cache** (`--cache-from/to`) | Cache records/layers imported/exported via registry/local/CI backend | When builder has access and cache source is declared | Fresh CI runner reuses output from an earlier build, even on a brand-new local builder |

**A secret mount is not a cache mount.** `type=secret` passes temporary credentials to a step; secret contents are not committed to the layer by design. However, a `RUN` command itself could write credentials into outputs/caches/logs—a separate supply-chain risk that changing cache flags will not fix.

### 4.1. Cache Mounts Do Not Live in the Normal Image Output

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm \
    npm ci
```

`/root/.npm` above is a **BuildKit cache mount**, useful for speeding network downloads, whose contents persist on the builder and get reused. `docker build --no-cache` **does not promise to wipe this cache mount**: `RUN` may re-execute and still read cached package data managed by the package manager.

If you suspect stale dependencies, inspect the **lockfile, registry URL, checksums, package manager policy, and exact cache ID** before wiping the entire builder cache. Cache mounts can also be garbage-collected or absent on another builder; never design builds that break if the cache directory is empty.

### 4.2. External Cache and Remote Builders

```bash
# Read-only: view builders and selected builder.
docker buildx ls
docker buildx du

# CI syntax example requiring configured registry; DO NOT run without authorization.
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:cache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:cache,mode=min \
  --tag registry.example.invalid/team/app:ci-123 \
  --push .
```

A CI build can hit cache even with an empty local runner because `--cache-from` imported layers from the registry. Scope caches appropriately by **branch/trust boundary/architecture/dependencies**. Never allow untrusted PRs to overwrite caches trusted by release builds; cache is an **integrity-affecting input**, not just a speed optimization.

With the Buildx `docker-container` driver or a remote builder, `docker buildx build -t app:dev .` **does not always load the image into the local Docker Engine**. Pass `--load` when you need the image locally, or `--push` to publish to a registry as required, and verify build metadata/output.

## 5. Build Logs: Reading `CACHED`, `DONE`, `COPY`, and Image Outputs Correctly

To view detailed BuildKit output, run:

```bash
docker build --progress=plain -t cache-trace-lab:local .
```

BuildKit prints `CACHED` for reused steps and `DONE` or export details on completion. **A `CACHED` line is not an error**; it is evidence that the step matched its cache key. If output is unexpectedly stale, locate the **first step that should have depended on the new data yet lacked that input**.

| What you see | What to infer | What NOT to infer |
| --- | --- | --- |
| `RUN ... CACHED` | Builder skipped re-running step and reused result | Image is definitely outdated or buggy |
| `COPY ... CACHED` | Source/metadata matched the step's cache criteria | Every file in the repository was checked |
| `exporting to image` | Builder created/prepared output image per exporter | Running container switched to the new image |
| `writing image sha256:...` | An image ID/digest was recorded in builder logs | Registry tag or Compose container already updated |
| Build exits with code 0 | Build graph satisfied its own steps | Artifact passed tests, is latest, or is prod-ready |
| No shell output from `RUN` | Step was cached or log output minimized | Script is missing or omitted from image |

### 5.1. When Should You Compare Digests/IDs?

```bash
docker image inspect cache-trace-lab:local --format '{{.Id}}'
docker image inspect cache-trace-lab:local --format '{{json .RepoDigests}}'

# If the container belongs to a specific Compose project:
docker compose -p cache-trace-lab ps -q reader
docker inspect --format 'container_image_id={{.Image}}' CONTAINER_ID
```

A container's `.Image` is the image ID that created it. `RepoDigests` may be empty for locally built and tagged images; do not assume every local image has a registry digest. Verify you are inspecting the right daemon/context and platform before concluding which image is running.

## 6. Lab A: Source Changes Yet an Earlier `RUN` Still Returns Old Output

**Objective:** Prove that a single build can **simultaneously** include new source contents and a cached older `RUN` result—expected Dockerfile behavior, not Docker ignoring changes.

Run this only on a learning Docker context/daemon. Before starting, verify no one else already has containers/projects/images named `cache-trace-lab`.

### 6.1. Create a Lab Directory and Two Files

Create a fresh directory free of real files, and write `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app

# No source input; timestamp is computed only when RUN executes.
RUN date -u +%Y-%m-%dT%H:%M:%SZ > /app/build-time.txt

# This step takes message.txt from the build context as input.
COPY message.txt /app/message.txt

CMD ["sh", "-c", "printf 'source='; cat /app/message.txt; printf 'built_at='; cat /app/build-time.txt"]
```

Create initial `message.txt`:

```text
version=one
```

**Order matters:** `RUN date` **precedes** `COPY message.txt`. Modifying `message.txt` affects `COPY` and steps after it; it does not require re-running the earlier `RUN date`.

### 6.2. Build 1

```bash
docker context show
docker image inspect cache-trace-lab:local --format '{{.Id}}' 2>/dev/null || true

docker build --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Illustrative output (actual timestamp will differ):

```text
source=version=one
built_at=2026-11-30T10:00:00Z
```

Do not treat the sample timestamp string as a literal pass criterion; save your own build's `built_at` value in your notes.

### 6.3. Edit Source, Build 2

Change `message.txt` to:

```text
version=two
```

Then run:

```bash
docker build --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Expected:

- `source=version=two`: the new source entered the image.
- `built_at` may **match Build 1**: `RUN date` hit cache and did not re-run.
- Build logs show `COPY message.txt` evaluated with new content while `RUN date` shows `CACHED`.

This is not a `COPY` bug. It is the difference between a **tracked input** and a **dynamic value produced inside `RUN`**.

### 6.4. Use `--no-cache` to Test a Hypothesis, Not as Default Policy

After waiting a second so the UTC clock advances:

```bash
docker build --no-cache --progress=plain -t cache-trace-lab:local .
docker run --rm cache-trace-lab:local
```

Expect `built_at` to update because `RUN date` re-executed. This is a **verification test confirming the stale value came from build-instruction cache**. `--no-cache` does not guarantee the newest base image, does not clear every cache mount, and does not update running containers by itself.

**In real systems:** If build timestamps are needed for traceability, pass version/build metadata from a pipeline with clear provenance instead of non-deterministic `RUN date`; never enable `--no-cache` on every build just to see timestamps update.

## 7. Lab B: New Image Exists Yet the Compose Container Still Shows the Old Build

**Objective:** Prove that "Dockerfile build cache" and "Compose container lifecycle" are **two separate layers**. `docker compose restart` does not build a new image; `docker compose up` does not automatically rebuild every source edit by default.

### 7.1. Create `compose.yaml`

Reuse the directory containing `Dockerfile` and `message.txt` from Section 6. Create `compose.yaml`:

```yaml
services:
  reader:
    build:
      context: .
    image: cache-trace-lab:local
    command: ["sh", "-c", "sleep 3600"]
```

Because `command` overrides the image `CMD`, `reader` stays running long enough for us to read files via `docker compose exec`. No published ports, bind mounts, or named volumes are used, avoiding confounding factors.

### 7.2. Initialize Project and Record Image ID

Assuming you completed Section 6 and `message.txt` is currently `version=two`, first run:

```bash
docker compose -p cache-trace-lab config
docker compose -p cache-trace-lab ps -a

# Proceed only if this project does not belong to someone else.
docker compose -p cache-trace-lab up -d --build reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

CID_BEFORE="$(docker compose -p cache-trace-lab ps -q reader)"
docker inspect --format '{{.Image}}' "$CID_BEFORE"
```

Expect the file inside the container to return `version=two`. Save both container ID and image ID for comparison.

### 7.3. Edit File Without Building

Update `message.txt` to:

```text
version=three
```

Then run:

```bash
# Restarts only the existing container; does not build a new image.
docker compose -p cache-trace-lab restart reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

# up without --build does not automatically rebuild source edits.
docker compose -p cache-trace-lab up -d reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt
```

Expect it to still return `version=two`. **BuildKit did not pick a stale cache**: Compose was never instructed to rebuild from source in this step.

### 7.4. Build the Target Service and Apply the New Image

```bash
docker compose -p cache-trace-lab build reader
docker compose -p cache-trace-lab up -d reader
docker compose -p cache-trace-lab exec -T reader cat /app/message.txt

CID_AFTER="$(docker compose -p cache-trace-lab ps -q reader)"
docker inspect --format '{{.Image}}' "$CID_AFTER"
```

Expect `version=three` and a recreated container referencing the newly built image ID. Compose detects that the image ID/config changed and recreates the service container during `up`.

If you specifically need to recreate when neither image nor config changed, `--force-recreate` exists, yet **never use it to mask a failure of sources to enter the build context**. `--force-recreate` does not rebuild images either.

### 7.5. Scoped Lab Cleanup

```bash
docker compose -p cache-trace-lab down

# Only if this exact image belongs to your lab and no container uses it:
docker image rm cache-trace-lab:local
```

Do not run `down -v` (this lab uses no volumes), `docker system prune`, or `docker builder prune`. The lab source folder on the host can remain for review. If the project/image name already existed prior to your lab, **do not delete someone else's resources**.

## 8. Compose Watch, Bind Mounts, and "I Edited Code Yet Still See Old Behavior"

In dev workflows, teams commonly use one of these patterns:

| Mechanism | When host source changes | When does the running process get new code? |
| --- | --- | --- |
| `build: .` + `docker compose up --build` | Builds new image if inputs change per Dockerfile/cache | When container is recreated from the new image |
| Bind mount `./src:/app/src` | Host file appears immediately inside container mount | When runtime hot-reloads, or app restarts/recompiles |
| Compose Watch `action: sync` | Syncs matching files into container | When app hot-reloads or re-reads files |
| Compose Watch `action: rebuild` | Rebuilds image and replaces container on watched edits | When new service starts per lifecycle |
| Compose Watch `action: sync+restart` | Syncs files then restarts container | When restarted process reads synced config/source |

**Bind mounts do not automatically recompile a Java JAR, TypeScript bundle, or Go binary.** If the app executes `/app/app.jar` while you only bind-mount `/workspace/src`, host edits do not update running bytecode.

### 8.1. A Mount Can Mask Files Built into the Image

```yaml
services:
  web:
    build: .
    volumes:
      - ./web:/app
```

If the Dockerfile ran `COPY` to place source/compiled assets into `/app`, yet Compose **bind-mounts `./web` over `/app`**, the image's contents at that path are **obscured** by the host directory. Successfully building a new image **does not ensure** files seen inside the container come from the new image. Non-empty named volumes can obscure image paths similarly. Docker Docs notes that mounting over a non-empty destination hides existing image data until the mount is removed or handled cleanly.

To verify read-only:

```bash
CID="$(docker compose -p PROJECT ps -q web)"
docker inspect --format '{{json .Mounts}}' "$CID"
docker inspect --format 'image_id={{.Image}}' "$CID"
docker compose -p PROJECT exec -T web sh -c 'ls -la /app'
```

`sh` requires a shell inside the image. For distroless images, rely on `docker inspect`, approved debug tooling, or app version endpoints—never alter production images just to add a shell.

### 8.2. Watch Does Not Track Every File

Compose Watch relies on `develop.watch` and explicit `sync`, `rebuild`, or `sync+restart` actions. It respects `.dockerignore`, watch ignore rules, and project paths. Missed updates often trace back to wrong `path`/ignore patterns or a service defining `image:` without `build:`.

Do not assume `docker compose up -d` enables Watch. Run `docker compose up --watch` or `docker compose watch` per workflow, and check Compose version support on your platform.

## 9. Base Images, Tags, and Rebuilds Still Carrying Old Environments

```dockerfile
FROM eclipse-temurin:21-jre-jammy
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The tag `21-jre-jammy` can move over time as maintainers update JRE and OS packages. If a build does not refresh the base image per policy, outputs may continue using a cached base layer.

| Goal | Option | Notes |
| --- | --- | --- |
| Rebuild steps using current local inputs | `docker build --no-cache` | Does not guarantee pulling a newer base |
| Fetch fresher base when tag may have moved | `docker build --pull` | Does not guarantee updating other unpinned dependencies |
| Both bypass cache and refresh base per policy | `docker build --pull --no-cache` | Slow and can shift many versions; not for every build |
| Pin a fixed, controlled base image | `FROM repo@sha256:...` | Aids reproducibility; requires planned digest bumps |
| Verify which image runs | `docker inspect --format '{{.Image}}' CID` | Never infer solely from Compose/YAML tags |

Similarly, `docker compose pull` downloads registry images; it does not build local sources in `build.context`. For prebuilt `image:` services, manage `pull_policy`/`--pull` and check digests. For `build:` services, run `docker compose build` or `up --build` on the target project.

**Never treat `--pull` and `--no-cache` as a cure-all for production errors.** They can produce an image that diverges from tested builds, change package versions unexpectedly, and slow recovery. Release pipelines should tie image digests to commit/build provenance and allow clean rollbacks.

## 10. Multi-Stage Builds and Targeting the Wrong Output

In a multi-stage Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY src.txt .
RUN cp src.txt /work/compiled.txt

FROM alpine:3.21 AS runtime
COPY --from=build /work/compiled.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

You might accidentally build with `--target build` and test only the builder stage instead of the runtime stage. A wrong `COPY --from=build` path or copying a stale un-rebuilt artifact also leaves the final image missing intended code.

Diagnose:

```bash
docker buildx ls
docker buildx build --progress=plain --target runtime --load -t stage-lab:local .
docker image inspect stage-lab:local --format '{{.Id}}'
docker run --rm stage-lab:local
```

This snippet is **illustrative syntax**; run it only if you created a matching `src.txt` in a **dedicated lab folder**. `--load` brings the built image into the local Docker Engine when the selected builder does not load automatically. On multi-platform builds, `--load` has backend/image-store limitations; check `--push` and platform strategy accordingly.

When "changes are missing," verify the **final target, artifact path, builder/output driver, and platform** before wiping cache. BuildKit may have cached or built a stage properly while you are inspecting the wrong image.

## 11. Evidence-Driven Investigation Workflow, Least-to-Most Impact

Good diagnostics **preserve initial evidence**. If you wipe all images, containers, and build caches as soon as an error occurs, you lose the ability to see why old code ran while risking data loss or breaking rollback.

### 11.1. Step 0 — Freeze Hypotheses and Identify the Target

Document clearly:

- Which URL/port/service returns stale data? Queried from host or inside the Docker network?
- Which **source revision/commit** has the expected content, and what is actually observed?
- Did the last edit touch **source**, **Dockerfile**, **Compose config**, **base image**, **secrets**, or **volume data**?
- Are multiple builders/contexts, Compose projects, replicas, or reverse proxies involved?
- Does this environment hold critical data, rollback releases, or active CI workloads?

Never assume "saved in IDE" equals "read by builder." Check **host paths, CI commits, and resolved Compose models**.

### 11.2. Step 1 — Inspect Docker Context and Compose Model

```bash
# Does not alter containers, images, or cache.
docker context show
docker version
docker buildx ls

# If using Compose, run in the project's exact directory and -f set.
docker compose -p PROJECT config
docker compose -p PROJECT config --services
docker compose -p PROJECT ps -a
```

In `docker compose config`, examine `name`, `build.context`, `build.dockerfile`, `build.target`, `image`, `volumes`, `develop.watch`, `profiles`, `platform`, and resolved environment variables. **Never share full output if it contains secrets, internal addresses, or sensitive resource names.**

If `PROJECT` differs from the deployment project name, running `up` targets **a completely different group of containers**. Fix project/context first—no need to touch BuildKit cache.

### 11.3. Step 2 — Inspect Build Steps and Image Output

```bash
# Build only in an authorized environment with the right source context.
docker build --progress=plain -t diagnostic-image:local .

# Local image metadata after build.
docker image inspect diagnostic-image:local --format '{{.Id}}'
docker history --no-trunc diagnostic-image:local
```

Find the first anomalous step:

- If a `COPY` that should reflect a new file shows `CACHED`, inspect context, ignore rules, source path, metadata, and whether file contents truly changed.
- If a `RUN` fetching external data shows `CACHED`, its cache key lacked the dynamic dependency; consider pinning a version input or invalidating **only that stage**.
- If build logs show a new image yet runtime stays unchanged, inspect the **container image ID** instead of disabling build cache further.
- If using a remote Buildx builder and local image ID stayed unchanged, check `--load`/`--push` and the selected builder.

**`docker history` inspects instructions/history**, not a full audit of every file/layer/cache. It can expose metadata, build args, or sensitive commands; share output only with authorized reviewers.

### 11.4. Step 3 — Compare Running Image ID and Mounts

```bash
# PROJECT and SERVICE are symbolic placeholders; do not run verbatim.
CID="$(docker compose -p PROJECT ps -q SERVICE)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"

# Compare against the image tag referenced in Compose config.
docker image inspect IMAGE_TAG --format '{{.Id}}'
```

If the container's image ID differs from the tag's current image ID, the container has not been recreated. If they match yet files inside the container are old, check mounts and application behavior. **Never run `down -v` hastily**: deleting volumes is never a valid fix for an undiagnosed build cache issue.

### 11.5. Step 4 — Compare Container Filesystem Against App Response

On a lab container or authorized service:

```bash
docker compose -p PROJECT logs --tail=100 SERVICE
docker compose -p PROJECT exec -T SERVICE sh -c 'pwd; ls -la /app'
```

If the actual files are updated yet HTTP responses remain stale, move to application server caching/reloading or client/proxy layers. For distroless images without a shell, use app version endpoints, logs, and approved debug tools; never mutate a production filesystem just to "prove" build cache behavior.

### 11.6. Quick Decision Tree

```mermaid
flowchart TD
    A["Still seeing old output"] --> B{"Is new file in<br/>the build context?"}
    B -->|"No"| C["Fix context/.dockerignore/<br/>COPY and source revision"]
    B -->|"Yes"| D{"Build log shows unexpected<br/>CACHED step?"}
    D -->|"Yes"| E["Identify missing input:<br/>remote RUN/secret/cache mount"]
    D -->|"No"| F{"Was new image loaded/<br/>pushed to right target?"}
    E --> G["Pin revision or invalidate<br/>only needed stage"]
    G --> F
    F -->|"No"| H["Fix selected builder,<br/>--load/--push/tag/digest"]
    F -->|"Yes"| I{"Does container image ID<br/>match new image?"}
    I -->|"No"| J["Run Compose up -d on right project<br/>to recreate when needed"]
    I -->|"Yes"| K{"Does a mount mask /app or<br/>target artifact?"}
    K -->|"Yes"| L["Fix bind/volume/paths;<br/>do not delete data hastily"]
    K -->|"No"| M["Diagnose app/runtime cache,<br/>proxy, CDN/browser"]
```

## 12. Cache Invalidation Tools: Pick the Smallest Tool

| Tool | What does it actually do? | When to use | What it does **NOT** guarantee |
| --- | --- | --- | --- |
| Fix `COPY` path/context | Feeds new sources into build graph | Missing file / wrong folder | Does not recreate container |
| Update valid lockfile/revision pin | Changes a meaningful build input | Dependency/source truly changed | Does not update runtime until deployed |
| `docker build --no-cache` | Skips Dockerfile layer cache reuse for this build | Proving `RUN` cache is the cause | Does not pull newer base, wipe cache mounts, or update running containers |
| `docker buildx build --no-cache-filter STAGE` | Skips cache for **one or more named stages** | Dynamic input isolated to one stage | Does not guarantee tool caches inside stage are clean |
| `docker build --pull` | Attempts to pull newer base image for mutable tag | Updating base per release policy | Does not force every `RUN` to re-run |
| `docker compose build --no-cache SERVICE` | Rebuilds one service image without layer cache | Diagnosing a single service's build | Does not recreate running container on build alone |
| `docker compose up -d --build SERVICE` | Builds image then reconciles container | Source changed and needs deployment | Does not fix wrong source files or masking volumes |
| `docker compose up -d --force-recreate SERVICE` | Recreates container even if config/image unchanged | Stale container state or lifecycle test | **Does not rebuild**; old writable layer is discarded |
| `docker compose pull SERVICE` | Pulls service image from registry | Using prebuilt/tagged registry image | Does not build local sources |
| `docker builder prune` / `buildx prune` | **Deletes builder cache records** in scope | Approved cleanup/incident remediation | Does not fix context/container/app cache; impacts other builds |

**Distinguish `--no-cache` from `prune`:** `--no-cache` *bypasses* cache for the current build; `prune` *deletes* cache records, impacting other projects/jobs on the builder. Never issue global deletions just to verify whether one step is cached.

### 12.1. Stage-Scoped `--no-cache-filter` Instead of Rebuilding Everything

Suppose a Dockerfile defines:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
ARG PUBLIC_SOURCE_REV=revision1
RUN printf "%s\n" "$PUBLIC_SOURCE_REV" > /tmp/revision.txt

FROM alpine:3.21 AS runtime
COPY --from=fetch /tmp/revision.txt /app/revision.txt
CMD ["cat", "/app/revision.txt"]
```

Targeted syntax:

```bash
docker buildx build \
  --no-cache-filter fetch \
  --load -t stage-cache-lab:local .
```

`fetch` must be an **actual stage name** in the Dockerfile. This flag skips cache only for the specified stage while allowing valid reuse on other stages. For real fetches, pin **revisions/checksums** so you know which artifact was used; invalidating without controlling inputs can still yield non-reproducible results.

### 12.2. Never Delete Production Volumes or Containers to Fix Build Cache

`docker compose down -v` tears down containers and can **delete Compose-managed named/anonymous volumes**, destroying databases or uploads. `docker system prune -a --volumes` sweeps across **the entire daemon**, unaware that you are debugging one specific service.

If containers must be recreated, inventory writable layers/logs/volumes first. When the image is correct yet a volume masks files, **fix the mount destination/storage layout**—never treat data-bearing volumes as "cache to wipe."

## 13. Cache Is Not Always the Cause: Troubleshooting Scenarios Table

| Symptom | Possible cause | Evidence to gather | Fix |
| --- | --- | --- | --- |
| `RUN date` still prints yesterday | `RUN` step validly cached | `--progress=plain` shows `CACHED` | Use pinned build metadata or invalidate stage if needed |
| Edited file yet `COPY` unchanged | Wrong context, `.dockerignore`, file outside inputs | `docker compose config`, `COPY` path | Fix path/ignore and rebuild |
| `touch` didn't trigger rebuild | `mtime` is excluded from checksum | Same contents, `COPY` cache hit | Change actual content or real version input |
| `apt-get update` misses new metadata | `RUN` layer reused | Build log, image build history | Manage update stage/base with `--pull`/deliberate invalidation |
| Rotated secret yet no network request | Secret value not in cache key | Fetch step shows `CACHED` | Test stage no-cache, non-sensitive cache-bust |
| `--no-cache` still pulls old package | Package manager cache mount, lockfile pin, mirror/proxy cache | Cache mount ID, lockfile, registry diagnostics | Adjust exact cache layer/lockfile; don't prune blindly |
| Build right yet `docker images` still old | Remote Buildx output not `--load`ed | Builder driver and build output | `--load` or deploy by registry digest |
| Image tag updated yet app unchanged | Container running from old image ID | Compare container `.Image` vs. image inspect | `docker compose up -d` to reconcile/recreate |
| `docker compose restart` serves old code | Restart does not build or recreate | Logs, image ID before/after restart | Build + `up` on right project |
| `docker compose up` starts old service | No build requested | No build log, compose model | `compose build` then `up`, or `up --build` |
| `up --force-recreate` serves old code | Image itself is still old | Image ID before/after, build context | Rebuild right image before recreating |
| Image file new yet container shows old | Bind/volume mount masks image | `docker inspect .Mounts` | Redesign mount paths, preserve important data |
| Only one replica serves old version | Mixed replicas/images, stale proxy routing | List container IDs/digests, ingress logs | Uniform rolling deploy, check traffic |
| Edited code yet Java server runs old logic | Unrecompiled JAR, un-restarted JVM | Class/JAR mtime/content, process info | Build JAR properly, recreate or reload |
| Compose Watch does not sync | Wrong watch path, ignore rule, Watch not started | Compose config and Watch logs | Fix `develop.watch`, run `up --watch` |
| Laptop source new yet remote daemon old | Wrong Docker context / daemon bind source | `docker context show`, mount source | Select right context, ship artifact to right daemon |
| Registry tag name identical yet digest differs | Mutable tag, unexpected pull policy | `RepoDigests`, registry manifest/digest | Deploy by verified digest |
| Browser still sees old JS/CSS | CDN/browser/proxy cache | Response headers, asset hashes, direct origin | `Cache-Control`/versioned assets/targeted purge |
| Database retains old data after rebuild | Data lives in named volume/external DB | Mounts, connection strings, DB schema/version | Migration/dataset policy; never delete volume as cache |

### 13.1. Read the Table Left to Right

Pick **one** observed symptom and collect evidence before editing configuration. If the container already has the new image ID yet `.Mounts` shows `./web:/app`, investigating BuildKit cache further will never explain why runtime reads host files. Conversely, if the image ID never changed after building, go back to builder output and check context/cache.

## 14. CI/CD: Detecting When Build Succeeded Yet the Wrong Artifact Deployed

CI introduces indirection developers do not see directly:

```mermaid
flowchart LR
    GIT["Checked-out commit"] --> CI["CI runner: Dockerfile/context"]
    CI --> BK["Selected Buildx builder"]
    CACHE["Remote cache ref"] --> BK
    BK --> OUT{"Output exporter?"}
    OUT -->|"--load"| LOCAL["Image in runner daemon"]
    OUT -->|"--push"| REG["Registry: tag/digest"]
    OUT -->|"Cache only"| NONE["No artifact at deploy target"]
    REG --> DEP["Deployment pulls digest"]
    LOCAL --> TEST["CI container test"]
    DEP --> APP["Production container ID"]
```

### 14.1. Three IDs to Record in Release Logs

1. **Source revision:** built commit SHA/immutable source ref, not an ambiguous branch name.
2. **Build artifact:** image digest or image ID/platform from build output. For multi-platform, distinguish the manifest index digest from per-platform image digests.
3. **Deployment:** image ID/digest of actually running containers, along with project/cluster/environment.

Example attaching non-sensitive revision metadata to an image:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG VCS_REF=unknown
LABEL org.opencontainers.image.revision=$VCS_REF
CMD ["true"]
```

```bash
# Run only inside the exact Git checkout verified by CI.
REV="$(git rev-parse --verify HEAD)"
docker buildx build \
  --build-arg VCS_REF="$REV" \
  --load -t revision-lab:local .

docker image inspect revision-lab:local \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
```

A label is **pipeline-declared metadata**, not proof that the Dockerfile copied the right source files. Pair it with artifact checksums, automated tests, provenance, and trusted sources for complete evidence.

### 14.2. Treat Remote Cache as an Input to Release Builds

If CI imports `--cache-from` from a location writable by many contributors, build outputs can depend on cache records from other pipelines. Never let untrusted PR branches overwrite release cache refs, never pass production secrets into unreviewed Dockerfiles/scripts, and enforce dependency provenance/checksum checks.

**A cache hit does not prove the artifact passed tests.** A test stage can be cached if its inputs match; pipelines must define acceptance criteria and re-run policies for checks such as security scans or integration tests with external dependencies.

### 14.3. Reproducibility vs. Continuous Updates

Two goals often compete:

- **Reproducible builds:** Identical source revision, base digest, dependency lockfile, and build inputs → equivalent artifact independent of time or mirrors.
- **Fresh dependency updates:** Deliberately adopting newer base/package versions and re-running tests to ship patches.

Never rely on `RUN date` or unpinned `curl latest` to "stay fresh." Instead, **bump versions intentionally, pin sources, record provenance, and let deterministic steps reuse cache**.

BuildKit also supports `SOURCE_DATE_EPOCH` for reproducible timestamps; Docker Docs notes that changing it can affect cache for `WORKDIR` and subsequent steps. If a pipeline sets it to an ever-changing commit timestamp, frequent cache misses are expected behavior—not a broken cache.

## 15. When Is the Real Fault in Application/External Caches Outside Docker?

Sometimes the container image and files inside it are completely up to date, yet the app still serves old output:

- **Java/Spring Boot:** Running a precompiled `app.jar`, or classloader/HTTP response caches; mounting `src` does not replace JVM bytecode.
- **Node/Next/Vite:** Stale `dist/`, `.next/`, hashed assets, or browser service workers; dev servers use separate hot-reload mechanisms.
- **Python:** Worker processes haven't reloaded imported modules, stale `__pycache__`, or framework worker caching.
- **Redis/application data cache:** Data lives in an external cache server or process memory; rebuilding the image does not invalidate business data.
- **CDN/reverse proxy/browser:** Cached responses, upstream proxy routing to an old replica, `ETag`/`Cache-Control`, or service workers.
- **Database schema/volume:** Unrun migrations or app pointing to the wrong DB URL; a data volume surviving container recreate is expected behavior.

Approach:

1. Query the app origin/health/version endpoint **directly** (with proper permissions/network) and compare against proxy/browser results.
2. Inspect the actual file/artifact or version metadata inside the serving container.
3. Verify container/replica IDs, mounts, startup logs, and environment.
4. Only after confirming image/container accuracy should you invalidate app/CDN caches or restart per lifecycle.

**Warning:** `docker compose down -v` to "clear cache" can wipe databases and uploads. Application data caches need **their own policies**: TTLs, versioned keys, targeted purges, consistency rules, and clear operational ownership.

## 16. Security and Operations When Debugging Cache

A stale build isn't only a functional bug; it can also retain **unpatched** packages or base images. Conversely, forcing `--no-cache` on a pipeline with unpinned dependencies can suddenly pull untested versions.

### 16.1. Potentially Harmful Actions

| Reflex action | Risk | Safer path |
| --- | --- | --- |
| `docker system prune -a --volumes -f` | Wipes daemon-wide resources, losing writable data/anonymous volumes/caches and hurting other teams | Never use to diagnose; inventory and act on exact objects |
| `docker builder prune -a -f` | Wipes shared cache, slows CI/egress, destroys forensic cache data | Use `--no-cache-filter` or targeted non-sensitive cache-bust |
| `docker compose down -v` | May delete named volumes/databases | Inspect sources/mounts; preserve data |
| `docker image rm -f` across tags | Deletes rollback artifacts or images used by other projects | Never force-remove; verify owner and digest |
| Putting tokens in `ARG CACHEBUST` | Leaks secrets in history/cache/provenance | Use only non-sensitive cache-busters |
| Enabling verbose logs around secrets | Tokens/headers can land in CI logs | Redaction, secret mounts, narrow debug scope |
| Using `latest` to "always stay fresh" | Mutable tags break reproducibility | Pin digests and run controlled dependency bumps |
| Disabling CI caching permanently | Slow builds, excess dependency downloads, exposed to repo outages | Keep valid caching, declare inputs, use managed GC |

### 16.2. A Rotated Secret Is Not a Signal to Wipe Every Cache

BuildKit secret mounts do not alter cache keys when a secret's **value** changes. If a new token authenticates fetching a specific dependency **revision**, track the **dependency revision** independently so the fetch step runs whenever the revision updates.

If you suspect a credential leaked into an image or cache, that is a **supply-chain incident**, not merely stale cache. Prioritize revocation/rotation and auditing artifacts, logs, cache exports, and registry/CI permissions; local pruning cannot recall already-distributed copies.

## 17. Standardizing Prevention of Stale Builds

### 17.1. Designing Dockerfiles

1. Put stable steps first (base, dependencies) and fast-changing sources later.
2. `COPY` **manifest + lockfile** before installing dependencies; then `COPY` source code to compile.
3. Declare every output-affecting input: generated code, non-secret build-time env, compiler flags, dependency repos/versions.
4. Pin base images/dependencies per policy with documented update cadences.
5. Avoid relying on dynamic `RUN` outputs (clock/network "latest") without version/TTL controls.
6. Use `.dockerignore` to keep secrets and junk out of context, while ensuring required build inputs aren't excluded.
7. With multi-stage builds, copy only the right artifact and test the actual runtime stage.

### 17.2. Designing Compose and CI

1. Use **explicit** project names and build contexts instead of relying on default directory names in shared CI.
2. Tie image tags/digests to commits or releases; never share one mutable tag across uncontrolled deployments.
3. Enforce **build → test → load/push → deploy/recreate → verify**.
4. Emit image digest, source revision, platform, and container image ID into release audit logs.
5. Isolate untrusted PR Buildx builders/caches from trusted releases; govern cache import/export and permissions.
6. Use Compose Watch/bind mounts deliberately in dev; deploy immutable images in production without mounting random host source over artifact paths.
7. Expose health/version endpoints and log startup revisions; never log credentials/secrets.
8. Use managed BuildKit GC/retention policies rather than indiscriminate `prune -a -f` cron jobs.

### 17.3. Cache-Optimized Dockerfile Example with Accurate Inputs

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

# Lockfile is an explicit input to dependency installation.
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm \
    npm ci --ignore-scripts

# Source edits invalidate only from here onward.
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist /app/dist
CMD ["node", "/app/dist/main.js"]
```

**Preconditions for this template:** the real npm project must emit `/app/dist/main.js`, build must work with install scripts disabled, runtime dependencies must be bundled or copied cleanly, and scripts must pass security review. Do not blindly copy this into every Node project; the goal is seeing **lockfiles as inputs to dependency install, and source as input to compilation**.

If the app does not bundle runtime dependencies, the final stage must copy production dependencies cleanly. Disabling install scripts may not suit native modules; validate every choice with tests.

## 18. Decision Checklist Before Touching Cache

| Question | Sufficient evidence |
| --- | --- |
| Using the right Docker daemon/context? | `docker context show`, server version/context |
| Right Buildx builder and exporter? | `docker buildx ls`, `--load`/`--push`, artifact ID |
| What is the actual source revision? | Git checkout/source checksum/CI metadata |
| Are Dockerfile and context right? | `docker compose config`, `-f`, `.dockerignore`, `COPY` path |
| Which steps hit cache? | `docker build --progress=plain` |
| Is the changed input in the cache key? | `COPY`/`ADD`, `ARG`, remote data, secret ID/value, cache mount |
| Is the base image controlled? | Base tag/digest and `--pull` policy |
| Is the new image at the deploy target? | Local image ID, registry digest, platform |
| Was the container recreated? | Container ID and `.Image` before/after deploy |
| Does a mount mask the artifact? | `docker inspect .Mounts` |
| Does the app hot-reload/recompile? | App logs, processes, JAR/dist artifact |
| Are proxy/CDN/Redis/other caches involved? | Direct origin vs. upstream layer comparison |
| Will the fix destroy data? | Check named volumes, logs, rollback images, CI cache owners |
| Tested a narrow-scope check first? | `--no-cache-filter STAGE` or rebuilding one service |
| Verified the new version from the app? | Version/health endpoint, response, and image/container digest |

## 19. Exercises and Self-Assessment Questions

### 19.1. Hands-On Practice

1. Create the `Dockerfile` and `message.txt` from Section 6 and run Build 1. Record `source`, `built_at`, and image ID.
2. Update the file to `version=two` and rebuild with cache. Explain why `source` updated while `built_at` stayed old.
3. Run `docker build --no-cache` in your **dedicated lab** and compare build duration against the cached build.
4. Use Compose from Section 7: update source to `version=three`, run `restart` and `up -d` without building. Explain why contents stayed unchanged.
5. Run `docker compose build reader` then `up -d reader`; compare container image IDs and `cat /app/message.txt` output.
6. Inspect a `compose.yaml` with both `build.context` and `volumes`. Identify a case where a mount masks a file built into the image.
7. Design a Dockerfile for Java/Maven or Node/npm copying the lockfile before source. Indicate which steps miss cache when changing the lockfile vs. changing source.
8. On paper, distinguish "rotated token yet `RUN` cached" from "BuildKit secret leaked." Describe how to verify safely without printing credentials.
9. For the Buildx `docker-container` driver, explain why `--load` is needed to run images locally and when to use `--push`.
10. Analyze a CI setup sharing `--cache-from` between untrusted PRs and releases. Propose a safe trust boundary.
11. Draw a decision tree for "build succeeded yet web still serves old JS," checking image, container, mounts, reverse proxy, CDN, and browser cache in order.
12. Evaluate a proposal to run `docker system prune -a --volumes -f` to fix stale code: list what data could be lost and propose safe alternative checks.

### 19.2. Reasoning Questions

1. Why might changing only `mtime` on a source file fail to cache-miss `COPY`?
2. When `RUN date` precedes `COPY message.txt`, why doesn't editing source force `RUN date` to re-run?
3. Does `RUN apt-get update` automatically detect upstream package mirror changes?
4. Does changing secret mount contents invalidate `RUN`'s cache? How do secret ID/target differ?
5. Why isn't `docker build --no-cache` equivalent to `docker build --pull`?
6. Can cache mount `/root/.npm` still reuse data even with `--no-cache`? Why?
7. How can `.dockerignore` and `build.context` stop edited source files from entering an image?
8. If Buildx succeeds yet the local Docker Engine lacks the new tag, what builder/output settings should you check?
9. When does `docker compose up -d` recreate containers, and when is `--build` required?
10. Why doesn't `docker compose restart` deploy updated source/JARs?
11. Does `--force-recreate` rebuild images?
12. Why is `docker inspect .Image` more reliable than reading the image tag in the Compose file?
13. How can a bind mount at `/app` make a newly built image still show old code?
14. New image is right and files inside the container are right, yet the browser still shows old HTML: is that a BuildKit cache bug?
15. Can remote registry caches affect CI even when the local runner starts empty? Why?
16. Why are meaningful revision/digest inputs better than random timestamps for cache invalidation?
17. To refresh only a fetch stage in a multi-stage build, what tool fits better than full builder prune?
18. When can wiping cache destroy forensic evidence or slow incident recovery?

## 20. Conclusion and References

### 20.1. Principles to Remember

| Principle | How to apply |
| --- | --- |
| **Never call every stale value "build cache"** | Trace source → context → builder → image → container → mount → app/client |
| **Cache hits are conditional** | Inspect cache keys/instructions rather than judging solely by `CACHED` |
| **`COPY` and `RUN` track inputs differently** | `mtime` isn't hashed; `RUN` doesn't watch external URLs or clocks |
| **Secrets are not cache-busters** | Supply via secret mounts; use non-sensitive revisions for invalidation |
| **A new build is not a new container** | Reconcile/deploy after verifying image IDs |
| **Mounts can mask images** | Inspect source/destination/RW before blaming the Dockerfile |
| **Remote Buildx needs an explicit exporter** | `--load` for local, `--push` for registry; check platform/digest |
| **Use `--no-cache` selectively for diagnostics** | Prefer `--no-cache-filter` or single-service rebuilds |
| **Never bulk-prune to fix incidents** | Avoid `prune` and `down -v` on valuable data or shared hosts |
| **Trace by immutable artifacts** | Commit SHA, image digest, container image ID, and app version |

**Conclusion:** When a change "doesn't show up," find the **first boundary the new version failed to cross**. Docker/BuildKit caching usually behaves accurately for the inputs it knows about; faults typically stem from missing declared inputs, inspecting the wrong builder/image/container, a volume masking artifacts, or downstream application caches. Diagnose using **logs, IDs, build context, and mount metadata**, fix the faulty layer, and verify end-to-end rather than wiping all caches by guesswork.

### 20.2. Official References

- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): `COPY`/`ADD`, `RUN`, `mtime`, secret contents, and cache invalidation.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): Dockerfile ordering, context, cache mounts, and build efficiency.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN --mount`, `ARG`, `COPY`, `FROM`, `--mount=type=cache`.
- [Docker Docs — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/): `--no-cache`, `--no-cache-filter`, `--load`, `--push`, `--cache-from/to`, `--progress`.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): local, inline, registry, gha, and shared caches.
- [Docker Docs — Build garbage collection](https://docs.docker.com/build/cache/garbage-collection/): cache retention and BuildKit GC policies.
- [Docker CLI — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): building/rebuilding services and `--no-cache`.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): building, recreating, `--force-recreate`, and `--build`.
- [Docker CLI — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart does not update container configuration.
- [Docker Docs — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): sync, sync+restart, rebuild, ignore rules, and watch.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mounts obscuring image contents.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume content/lifecycle and mount masking.
- [Docker CLI — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): mutable tags over time and digest pinning.
- [Docker Docs — Compose in production](https://docs.docker.com/compose/how-tos/production/): rebuilding images and recreating services to deploy new code.
