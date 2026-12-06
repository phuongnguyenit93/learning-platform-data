# Reading Build Output to Find Slow Steps and Cache Misses

## 1. Objective and Real-World Scenario

A development team has a Dockerfile only a few dozen lines long, yet in CI every build takes several minutes. Runs on a laptop finish in seconds, while pipeline runs drag on for minutes. Changing one line of source code also forces library installation to rerun, even though the dependency manifest did not change. Those symptoms cannot be fixed effectively with vague advice like "use a smaller image" or "turn on caching."

To optimize with evidence, you must first **read the build progress output**, pinpoint which steps consume time, which are reused, and **why a subsequent build failed to hit the cache**. In modern Docker, BuildKit prints steps as a task graph, typically showing IDs like `#7`, operation descriptions, `CACHED`/`DONE` states, and execution durations.

This lesson belongs to the **Build Optimization** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, connecting Dockerfiles, images/layers, Docker Engine, BuildKit, and Buildx with CI optimization, disk management, dependency provenance, supply-chain security, and deployment troubleshooting.

After this lesson, you will be able to:

- Enable **`--progress=plain`** build output to analyze individual steps instead of staring at a collapsing progress bar.
- Distinguish time spent on **build context**, fetching metadata/images, `RUN`, `COPY`, multi-platform builds, and exporting images.
- Identify **cache hits**, **cache misses**, **cache invalidation**, and the limits of `CACHED` status.
- Diagnose root causes: poor Dockerfile ordering, oversized build contexts, premature `COPY . .`, dependency edits, base image updates, fresh builders, or unimported external caches.
- Tell the difference between BuildKit **layer/instruction cache** and **cache mounts**.
- Run a lab measuring three scenarios: unchanged inputs, application-code-only edits, and dependency-file edits.
- Propose targeted optimizations and verify them quantitatively without sacrificing reproducibility or build secrets.

## 2. Stages to Inspect During a Docker Build

Under BuildKit, a build does not execute a Dockerfile strictly linearly like a shell script. The builder constructs a **dependency graph** from the Dockerfile and build context, can run independent tasks in parallel, evaluates caches, fetches registry content, and exports image layers.

```mermaid
flowchart TD
    START["docker buildx build"] --> DEF["Load Dockerfile and frontend"]
    START --> CTX["Load .dockerignore and build context"]
    DEF --> META["Resolve base image metadata from registry or cache"]
    CTX --> COPY["COPY / ADD: compute input checksums"]
    META --> DAG["Build step graph"]
    COPY --> DAG
    DAG --> HIT{"Cache key match?"}
    HIT -->|"Yes"| CACHED["CACHED: reuse stored result"]
    HIT -->|"No"| RUN["Execute relevant RUN/COPY/ADD"]
    RUN --> STORE["Save result to cache if supported"]
    CACHED --> EXPORT["Export image / push / load"]
    STORE --> EXPORT
```

Commonly observed phases:

| Progress line group | Meaning | Bottleneck indicators |
| --- | --- | --- |
| `load build definition from Dockerfile` | Loads Dockerfile and frontend syntax | Unreachable file or slow frontend pull |
| `resolve image config`, `load metadata for ...` | Resolves base image manifest/tag/digest | Slow DNS, registry, authentication, or network |
| `load .dockerignore` | Reads context exclusion rules | Missing/wrong ignore rules leading to huge context |
| `load build context` | Provides needed files to the builder | Many files, large size, continuously changing files |
| `[stage n/m] COPY ...` | Copies a file set into a stage | Changed files invalidate `COPY` and downstream steps |
| `[stage n/m] RUN ...` | Runs commands such as package install, compile, tests | Slow downloads, compiler, I/O, or CPU |
| `CACHED` | Vertex result was reused | Good for speed, though verify freshness and exact inputs |
| `exporting layers`, `exporting manifest` | Exports image/config/manifest | Layer writes, compression, downloads, or pushes take long |
| `importing cache manifest`, `exporting cache` | Reads/writes external cache | Unreachable registry cache or cache transfer overhead |

**Key point:** wall-clock `docker build` duration can differ from the sum of step durations in logs because BuildKit executes some tasks concurrently. Never add up every line's timing and assume that equals total execution time.

## 3. Enabling Analyzable Output

### 3.1 Using BuildKit Plain Progress

In the directory containing your Dockerfile:

```bash
docker build --progress=plain -t build-analysis:demo .
```

Or with Buildx:

```bash
docker buildx build --progress=plain --load -t build-analysis:demo .
```

- `--progress=plain` prints readable, loggable, diff-friendly lines; far better for CI logs than the dynamic `auto` progress UI.
- `--load` loads the resulting image into the local Docker image store, typically for **single-platform builds** on compatible builders; multi-platform builds or other drivers may require `--push` or appropriate `--output` flags.
- `-t` names the resulting image; `.` is the build context.
- These examples require a valid Dockerfile and source files; they are not commands to run inside a documentation repository.

You can also set the environment variable using your shell's syntax:

```bash
BUILDKIT_PROGRESS=plain docker buildx build -t build-analysis:demo .
```

Inline variable assignment before a command uses POSIX shell syntax; PowerShell uses its own environment syntax, such as `$env:BUILDKIT_PROGRESS = "plain"` prior to running the command. When `--progress=plain` is passed directly on the command line, setting the environment variable is unnecessary.

### 3.2 Default Output vs. JSON Output

In interactive terminals, `--progress=auto`/`tty` continually overwrites lines on screen. When diagnosing slow builds in **CI**, `plain` is much easier to follow.

On supported Buildx versions, you can inspect machine-readable progress:

```bash
docker buildx build --progress=rawjson -t build-analysis:demo .
```

`rawjson` emits progress events for tooling to parse, though schemas and fields depend on Buildx/BuildKit versions. Do not treat it as a stable long-term metrics API. For human inspection, `plain` is the straightforward starting point.

### 3.3 Holding Measurement Conditions Comparable

Before measuring, record:

1. **Builder and driver:** `docker buildx ls` and `docker buildx inspect` show the active builder, driver, and supported platforms.
2. **Docker context/Engine:** `docker context show` clarifies which host the builder/daemon may run on.
3. **Build command:** `--platform`, `--target`, `--build-arg`, `--pull`, `--no-cache`, cache-from/to, and output flags.
4. **Inputs:** commit, Dockerfile, `.dockerignore`, dependency lockfiles, base image tag/digest.
5. **Cache state:** what caches the builder holds locally or remotely.
6. **Environment:** CPU, RAM, storage, network to registry, and concurrent runner load.

A build that is "slower than yesterday" does not prove the Dockerfile got worse if yesterday's cache was warm while today CI spun up a fresh builder or the registry network slowed down.

## 4. Reading a Typical BuildKit Log

**Illustrative sample output**, not an actual run log; IDs and timings vary across builders:

```text
#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 618B done
#1 DONE 0.0s

#2 [internal] load metadata for docker.io/library/python:3.13-slim-bookworm
#2 DONE 1.7s

#3 [internal] load .dockerignore
#3 transferring context: 96B done
#3 DONE 0.0s

#4 [internal] load build context
#4 transferring context: 2.8kB done
#4 DONE 0.1s

#5 [1/5] FROM docker.io/library/python:3.13-slim-bookworm
#5 CACHED

#6 [2/5] WORKDIR /app
#6 CACHED

#7 [3/5] COPY requirements.txt ./
#7 CACHED

#8 [4/5] RUN pip install -r requirements.txt
#8 CACHED

#9 [5/5] COPY app.py ./
#9 DONE 0.1s

#10 exporting to image
#10 exporting layers 0.1s done
#10 DONE 0.3s
```

### 4.1 Reading IDs, Descriptions, and Statuses

- `#8` is a BuildKit **vertex** ID used to group related lines. It is neither a permanent layer ID nor an immutable Dockerfile line number.
- `[4/5]` shows the step's position in the displayed stage; it does not mean the entire build strictly executes in print order.
- `RUN pip install ...` is the logical operation. `CACHED` means the builder **did not need to re-execute that operation during this build** because a reusable result existed.
- `DONE 0.1s` marks completion of that work, though that duration is not strictly process CPU time; it can include transfers, I/O waits, and overhead.
- `COPY app.py` rerunning while `RUN pip install` stays `CACHED` is the **desired** state when only application code changed.

### 4.2 How Important Is the `transferring context` Line?

`transferring context: 2.8kB` indicates how much build context data the builder received in that run. Because BuildKit can stream context on demand depending on cache and source type, do not treat one single figure as an absolute measure of total repository disk size.

If logs show hundreds of MB transferred or lengthy delays, audit `.dockerignore`, build context scope, and `COPY` instructions. Repositories with `node_modules`, `.git`, videos, logs, or old build artifacts readily trigger overhead and unwanted cache invalidations.

### 4.3 Can a Fast Cached Build Still Pull Base Metadata?

`CACHED` on a Dockerfile step does not mean **every action** bypassed the network. The builder may still resolve tag metadata from a registry or import external cache; those tasks show up in separate `[internal]` vertices.

Conversely, a `RUN` step without `CACHED` does not automatically mean the Dockerfile is "wrong": on a first build, the builder has no matching result yet, and a changed base image is also a valid cause.

### 4.4 Quick Reference for Log Signals

| Log signal | Initial interpretation | Next check |
| --- | --- | --- |
| `#N CACHED` | Cached result found for vertex | Is the cache based on intended, up-to-date inputs? |
| `#N DONE 87.4s` on `RUN pip install` | Dependency install is the slow step | Downloads, wheel compilation, DNS/proxy, platform, cache mount |
| `load build context ... 500MB` | Builder received substantial context data | `.dockerignore`, `COPY` targets, unnecessary generated files |
| `load metadata ... DONE 40s` | Base metadata resolution is slow | Registry, network, auth, DNS, proxy, cacheability |
| `COPY . .` misses cache every build | `COPY` inputs change or no cache exists | Identify changed files, build context, Git metadata, generated files |
| Many steps rerun after one `RUN` | An upstream step invalidated cache | Find the **first** uncached step, not only the most expensive one |
| `exporting layers` takes a long time | Exporting/compressing/writing image is expensive | Layer sizes, output mode, disk/registry throughput |
| `importing cache manifest` fails | External cache could not be fetched | Reference, credentials, registry support, cache type, builder |
| AMD64 fast, ARM64 via emulation slow | Compiler/tools running under emulation | Cross-compile or use native builders |

## 5. Isolating Slow Steps Without Confusing Symptoms and Root Causes

### 5.1 Categorizing Cost by Phase

Group log lines by phase:

1. **Before Dockerfile `RUN`:** context loading, Dockerfile loading, image metadata resolution, base image layer downloads.
2. **Mid-Dockerfile:** dependency installation, compilation, asset builds, tests, file `COPY`.
3. **Post-stage:** layer exporting, manifest writing, loading into Docker Engine, registry pushes, or cache exports.
4. **Outside the builder:** runner provisioning, CI queue wait times, registry login, deployment steps.

If the total pipeline takes 10 minutes while BuildKit logs report only tens of seconds, measure what happens **outside** `docker build` before touching the Dockerfile.

### 5.2 Finding the First Cache Miss

When comparing two builds of the same Dockerfile, walk from the earliest steps downward:

- Did the base image tag/digest change?
- Is `COPY requirements.txt` still `CACHED`?
- Did `RUN pip install` lose cache because the dependency file changed?
- Did `COPY app.py` miss cache because you actually edited code?
- Is there a `COPY . .` picking up files regenerated on every build and forcing all downstream steps to rerun?

The **slowest step** might be `RUN npm ci`, yet the **root cause** forcing it to rerun may sit at `COPY . .` **above** it. Fixing Dockerfile instruction ordering often matters far more than tweaking the install command itself.

### 5.3 Wall-Clock Latency Does Not Equal the Sum of Vertex Times

BuildKit can resolve metadata and process sources concurrently. One vertex reporting `DONE 20s` can overlap with another reporting `DONE 15s`; total wall-clock time need not be 35 seconds.

When prioritizing fixes:

- Measure overall build **wall-clock** duration.
- Inspect the longest vertices in `plain` output.
- Trace the **critical dependency path** that blocks the final stage.
- Change one variable at a time and re-run under identical conditions.

If registry networking is slow, adding CPU cores for Dockerfile compilation may barely move total time. If `exporting` is the bottleneck, reordering `RUN` steps will not fix it.

## 6. At What Level Does BuildKit Caching Operate?

The builder computes step cache keys from multiple inputs: Dockerfile instructions, stage config, parent state, `COPY`/`ADD` file inputs, build args, and related settings.

When a step's cache key matches a stored, accessible result, BuildKit reuses it instead of re-executing the step. On a **cache miss**, BuildKit executes the step and downstream dependent steps may miss cache too.

### 6.1 What Commonly Triggers a Cache Miss?

| Change | Likely cache impact | Notes |
| --- | --- | --- |
| Edit `requirements.txt` and `COPY` it | `COPY` and subsequent `RUN pip install` miss cache | Expected because dependency inputs changed |
| Edit `app.py` while `RUN pip install` precedes `COPY app.py` | Usually only `COPY app.py` and downstream steps miss | Desired layout |
| `COPY . .` before dependency install | Source edits can force `RUN pip install` to miss | Separate copying of dependency manifests |
| Edit Dockerfile `RUN` command | That `RUN` vertex and downstream dependents miss | Cache key incorporates the operation definition |
| Change an `ARG` used in a step | Can invalidate related steps | Depends on scope and where `ARG` is consumed |
| Change base image or digest | Steps built atop that base recompute | Fixed tags do not always mean fixed digests |
| Fresh CI runner lacks prior cache | Most steps run anew | Caches do not magically transfer to fresh hosts |
| Edit `.dockerignore` changing `COPY` inputs | Can change `COPY` step checksum | Broad, volatile contexts destabilize cache |
| Pass `--no-cache` | Skips reusing applicable step cache results | Cold-ish diagnostic test, not a speed optimization |
| Pull newer base with `--pull` | Can change parent image | Needed for security updates; cache invalidation is expected |

**Do not equate mtime with content.** For `COPY`/`ADD`, BuildKit/Docker evaluates relevant file attributes to key the cache; **changing only a file's modification time without changing content or tracked attributes usually does not cause a cache miss**. By contrast, `chmod`, content edits, or adding/removing files in `COPY` scope can miss cache.

### 6.2 Build Cache Does Not Detect External Internet Changes Inside `RUN`

Example:

```dockerfile
RUN curl -fsSL https://example.invalid/script.sh -o /tmp/script.sh
```

If the Dockerfile and input cache key stay unchanged, the builder can return `CACHED` **without ever hitting that URL again**. That boosts speed yet becomes dangerous if you assume every build pulls fresh external scripts.

For dependencies, favor **pinned versions and checksums**, commit lockfiles to source control, govern trusted sources, and update intentionally. Avoid piping unverified remote scripts into images. Never rely on `--no-cache` as a substitute for safe dependency management.

### 6.3 A Cache Miss Can Be the Right Result

A base image patch or lockfile update should trigger fresh build steps. Optimization does not mean hitting 100% `CACHED` everywhere; it means:

- When **logical inputs are unchanged**, reuse cache properly.
- When **material inputs change**, re-execute the exact steps needing updates.
- Never invalidate heavy steps due to unrelated file edits.
- Never let stale caches mask security patches or dependency updates.

## 7. Dockerfile Ordering Dictates Invalidation Scope

### 7.1 Unoptimized Pattern

Example Dockerfile using Python dependencies:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "app.py"]
```

Drawback: editing `app.py` or any file swept up by `COPY . .` alters the `COPY` output. Because `RUN pip install` comes afterward, it can rerun even though `requirements.txt` never changed.

If the directory contains generated files like `.git`, `__pycache__`, test reports, or virtual environments, invalidation becomes even less predictable.

### 7.2 Separating Dependencies and Source

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY app.py ./
USER 65532:65532
CMD ["python", "app.py"]
```

Benefits:

1. `COPY requirements.txt` depends solely on the dependency declaration file.
2. `RUN pip install` can show **`CACHED`** when the manifest is unchanged and the builder has matching cache.
3. `COPY app.py` comes **after** dependency installation, so code edits skip reinstalling libraries.
4. BuildKit cache mount lets pip reuse downloaded packages **when `RUN` actually needs to rerun**.
5. Runs the app under a non-root UID/GID when root privileges are unnecessary.

**Note:** `pip install` in this example installs packages into the image's `site-packages`, while the cache mount holds only pip's download cache; installed packages still reside in the `RUN` step's output image layer. For real applications, use lockfiles/pinned versions, supported base images, and vulnerability scanning.

### 7.3 `.dockerignore` Baseline

A `.dockerignore` at the build context root can start with:

```dockerignore
.git
.venv
__pycache__/
*.pyc
.pytest_cache/
.coverage
dist/
build/
node_modules/
*.log
```

Exclude only what is **unneeded** for the build. Never copy this list blindly to every project: some projects consume pre-built artifacts or Git metadata for versioning; design controlled inputs for those cases.

`.dockerignore` reduces transferred data, cuts cache noise, and helps avoid pulling sensitive files into the context. Still, **never treat `.dockerignore` as an absolute security boundary**: keep secrets out of source/build contexts, and use BuildKit secrets for authenticated steps.

### 7.4 When Multiple Source Directories Exist

If only `src/` and specific configs are needed, `COPY src/ ./src/` narrows the invalidation surface better than `COPY . .`. Still verify every runtime resource needed by build/tests is copied so the image lacks nothing.

In monorepos, choose a narrow **build context** where possible rather than sending the entire repository every time. Never omit shared dependency/lockfiles or required inputs solely to chase cache hits.

## 8. Cache Mounts vs. Layer Cache: Two Separate Mechanisms

BuildKit supports `RUN --mount=type=cache` to retain cache directories for tools like pip, npm, Go, or OS package managers.

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

Comparison:

| Mechanism | When is it used? | Example |
| --- | --- | --- |
| **Build step/layer result cache** | When the cache key matches and stored result exists, `RUN` is skipped | Log prints `CACHED`; pip does not execute |
| **Cache mount** | When `RUN` executes, tools inside can read/write the mounted cache directory | Lockfile changed, pip reruns yet installs faster using cached wheels/downloads |
| **External cache import/export** | Transfers build/cache records across builders/runners when configured and authorized | CI passes `--cache-from` pointing to a registry |
| **Registry / image store** | Stores or distributes final images/artifacts | `--push`, `--load`; distinct from internal BuildKit caches |

`RUN --mount=type=cache` **does not cause `RUN` to print `CACHED`**: they are two independent optimization layers. Cache mounts are not guaranteed to persist forever; BuildKit can garbage-collect them, or fresh runners may lack mount contents. Builds must **succeed even when the mount is empty**.

For shared cache mounts, concurrent access can corrupt tools unsafe for parallel writes; Dockerfiles support appropriate `sharing` modes like `locked` when needed. Never store secrets in a cache mount as if it offered secret-mount isolation.

### 8.1 Do Not Combine pip `--no-cache-dir` When You Want to Keep pip Cache

Example:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

Adding `pip install --no-cache-dir` stops pip from writing/using its download cache, undermining the cache mount. With a BuildKit cache mount, downloaded cache stays out of final image layers automatically, so `--no-cache-dir` is unnecessary to prevent image bloat.

### 8.2 `--no-cache` and Cache Mounts

Running:

```bash
docker buildx build --no-cache --progress=plain -t build-analysis:nocache .
```

instructs the builder not to reuse cached build step outputs. However, cache mounts may still contain data retained from earlier builds depending on builder and config. Thus `--no-cache` does not guarantee an **absolute zero-cache cold build** from scratch.

Avoid enabling `--no-cache` for routine CI builds: it throws away layer caching and increases network/registry load. Use it intentionally for diagnostics or forced refreshes.

## 9. Practice: Identifying Cache Misses Across Three Builds

**Goal:** compare BuildKit output when (A) inputs are unchanged, (B) only application code changes, and (C) the dependency file changes. Practice on a **test Docker Engine** inside a dedicated lab directory; never run cache-pruning commands on shared builders.

**Prerequisites:** working Docker CLI and Buildx, Engine able to pull `python:3.13-slim-bookworm` and reach the package index to install Flask. Commands use POSIX shell syntax; in PowerShell, run single lines rather than backslash line continuations.

### 9.1 Create Three Files

File `requirements.txt` (for learning only; real teams update and secure versions per policy):

```text
Flask==3.1.0
```

File `app.py`:

```python
from flask import Flask

app = Flask(__name__)

@app.get("/")
def index():
    return "version-a\n"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY app.py ./
USER 65532:65532
EXPOSE 8080
CMD ["python", "app.py"]
```

Optional: add `.dockerignore` in the lab directory to exclude `.git`, `__pycache__`, and unneeded files. Flask's development server is for lab use only, not production serving.

### 9.2 Build A1: Record Baseline

Inside the directory holding the three files:

```bash
docker context show
docker buildx ls
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Record:

- Duration of `load metadata` and `load build context`.
- Duration of `COPY requirements.txt`.
- Duration of `RUN ... pip install`.
- Duration of `COPY app.py` and `exporting to image`.
- Which vertices report `CACHED`.

**Note:** A1 is not necessarily a "cold build" if your builder already cached the base image or files earlier. Do not wipe system-wide caches to force a cold build; simply document the observed cache state.

### 9.3 Build A2: Edit Nothing

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Expected with unchanged builder/cache: most Dockerfile steps report `CACHED`, including `RUN pip install`. You may still see metadata resolution and export times, since those run independently of re-executing pip.

If A2 misses cache, check: did the builder change, did build flags differ from A1, did the base image update, or did background tooling alter context files?

### 9.4 Build B: Edit Only `app.py` Content

Change only the response string from `version-a` to `version-b` in `app.py`, leaving `requirements.txt` untouched.

```python
@app.get("/")
def index():
    return "version-b\n"
```

This is a **replacement snippet inside the existing file**, not a complete standalone `app.py` overwrite. Rebuild:

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Expected outcome:

| Step | After editing only `app.py` |
| --- | --- |
| `COPY requirements.txt ./` | Usually `CACHED` |
| `RUN ... pip install -r requirements.txt` | Usually `CACHED` |
| `COPY app.py ./` | Reruns because input changed |
| `exporting to image` | Can create/export updated layer or manifest |

If `pip install` reran too, identify what else changed: updated base tag, different builder/cache, edited Dockerfile, touched `requirements.txt`, or evicted cache records.

### 9.5 Build C: Edit Dependency Input

Update `requirements.txt` to a verified version permitted in your lab environment, or add a governed package, then build:

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

`COPY requirements.txt` and `RUN pip install` must recompute when the file truly changed. The `/root/.cache/pip` **cache mount** can still let pip reuse previously downloaded packages, yet `RUN` **is no longer `CACHED`** when dependency inputs change.

Never add arbitrary packages from unverified sources; in real pipelines, lock transitive dependencies with proper lockfile tooling and review patches.

### 9.6 Lab Observation Worksheet

Fill from **actual logs**, never guessed seconds:

| Observation | Build A1 | Build A2 | Build B | Build C |
| --- | --- | --- | --- | --- |
| Did builder/cache source stay identical? | | | | |
| `load metadata` (duration) | | | | |
| `load build context` (duration/bytes) | | | | |
| `COPY requirements` (`CACHED` or `DONE`) | | | | |
| `RUN pip install` (`CACHED` or `DONE`, duration) | | | | |
| `COPY app.py` (`CACHED` or `DONE`) | | | | |
| `exporting` (duration) | | | | |
| Total wall-clock duration | | | | |

**Expected conclusion:** good optimization does not mean every step always prints `CACHED`; it means source edits avoid reinstalling dependencies while dependency edits trigger proper rebuilds. Measured logs verify this behavior.

### 9.7 Inspect Image After Building

```bash
docker image inspect build-inspect-010:demo
docker image history build-inspect-010:demo
```

`history` outlines the image's instructions/layers, yet **is not** a per-build cache hit/miss counter or BuildKit vertex timer. A `RUN` entry in image history does not prove it executed during the latest build.

You can remove just the **lab-created** image when done:

```bash
docker image rm build-inspect-010:demo
```

Do not remove `python:3.13-slim-bookworm` or wipe the entire builder cache just to clean up a lab on a shared Engine.

## 10. CI Uses Ephemeral Builders: Why Is Local Fast Yet Pipeline Slow?

On a laptop, the builder keeps cache across runs. In CI with ephemeral runners, each job may spin up a fresh builder with an empty cache. Even a well-ordered Dockerfile must rerun `RUN pip install` unless an external cache is imported.

### 10.1 Troubleshooting Cache Misses in CI

When A2 hits `CACHED` locally yet misses in CI, check in order:

1. Does CI use the exact same Dockerfile, context, lockfile, and target platform?
2. Does the runner create a fresh builder for every job?
3. Is `--cache-from` configured to import an appropriate cache?
4. Was the registry cache reference previously exported, and does CI have read permissions?
5. Did `importing cache manifest` succeed, or did authentication/network fail?
6. Does `--cache-to` save needed outputs for the right stage and branch/scope?
7. Do CI base images or build args differ from the laptop?
8. Does CI pass `--no-cache` or force `--pull` when you expected warm caching?

### 10.2 Buildx Registry-Backed Cache Example

Syntax example for an environment **already granted registry permissions**:

```bash
docker buildx build \
  --progress=plain \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --push \
  -t registry.example.com/team/app:1.0 .
```

This is an **illustrative example**, not runnable verbatim: `registry.example.com` must be replaced with a real registry, proper credentials, and a suitable cache-overwrite policy. Cache export/import support depends on the builder driver, config, and registry; never assume every version/driver supports `type=registry`.

Meaning:

- `--cache-from` asks BuildKit to look for cached results exported at the specified reference.
- `--cache-to` exports cache metadata/contents so later builds can reuse them.
- `mode=max` exports cache for eligible intermediate stages/steps (unlike minimal default mode), aiding multi-stage builds at the cost of higher storage and transfer volume.
- `--push` publishes the built image to the registry; build cache and image output are **two separate concepts**.

A shared cache reference can be overwritten by concurrent pipelines. Scope cache refs by branch/trust boundary, enforce least-privilege access, and define retention policies to avoid collisions and cache poisoning.

### 10.3 Not Every Cache Import Guarantees a Cache Hit

Seeing `importing cache manifest` in logs **does not prove** `RUN` will print `CACHED`. Inputs must still match: base image, lockfile, build args, platform, frontend, and related settings. When no matching record exists or can be fetched, the builder reruns the step.

Remote caching also incurs network transfer overhead. For very small builds, downloading/importing cache can cost more time than running the step directly; measure before rolling it out widely.

## 11. Bottlenecks Outside `RUN`: Context, Base, Export, Platform

### 11.1 Oversized Build Context

Signal:

```text
#4 [internal] load build context
#4 transferring context: 462.3MB 18.6s
```

Illustrative numbers. Usually caused by unneeded files or regenerated outputs inside the context. Remedies:

- Add `.dockerignore` and narrow `COPY` sources.
- Select a tighter build context if a monorepo allows.
- Avoid `COPY . .` when only a few directories are needed.
- Avoid generating large artifacts inside the context before building unless required.

### 11.2 Slow Base Image Metadata or Pulls

Slow `load metadata for ...` or errors like `401`, `429`, DNS/proxy issues. Checks:

- Registry endpoint, pull permissions, rate limits/throttling.
- Whether the Docker context and builder have the network access you expect.
- Whether the tag/digest actually exists for the target platform.
- Whether the base image is being updated or its repo was retired.

Never bypass TLS verification or switch to untrusted images as a workaround. Use approved registries, governed mirrors/proxies, and proper credential management.

### 11.3 Slow `RUN` Compilation/Installation

Distinguish between:

- **Slow downloads:** package registry/proxy/DNS, missing package-manager cache.
- **Slow compilation:** low CPU/RAM, native extensions, toolchain overhead, QEMU emulation.
- **Slow I/O:** runner disk performance, huge file counts, host antivirus/indexers.
- **Frequent cache misses:** poor Dockerfile `COPY` placement or builders not retaining cache.

If a build feels slow **even though `RUN` shows `CACHED`**, the time is going into another vertex. Follow the logs instead of guessing from command names.

### 11.4 Slow Export/Push

`exporting layers` or `pushing layers` can dominate runtime even when every upstream build step is `CACHED`. Check:

- Which image/layer is large; were toolchains or test artifacts accidentally copied?
- Did a multi-stage runtime strip build dependencies?
- Output mode: local `--load`, registry `--push`, OCI/tar differ in cost.
- Network throughput and registry region.
- Are you re-pushing unchanged blobs or generating a new digest every run?

Never use `docker image history` as a timer for export duration; it inspects image structure. Layer sizes and build logs guide export optimization.

### 11.5 Multi-Platform Builds and Emulation

Example:

```bash
docker buildx build --progress=plain \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/app:multi .
```

Illustrative command requiring a prepared registry and builder; never run against shared environments without authorization.

When targeting ARM64 on an AMD64 builder, `RUN` commands can execute under QEMU emulation and run markedly slower. With Go or cross-compile-capable toolchains, you can use `FROM --platform=$BUILDPLATFORM` on the build stage with `TARGETOS`/`TARGETARCH`, while keeping the runtime stage on the target platform. Do not apply that blindly when apps require native compilation, cgo, or platform-specific ABIs.

Each platform produces distinct cache keys and outputs. Do not compare ARM64 and AMD64 builds expecting 100% shared cache hits.

## 12. Choosing Tools to Inspect Caching and Build History

| Tool | Use it to see | Does NOT replace |
| --- | --- | --- |
| `docker buildx build --progress=plain` | Per-vertex progress, `CACHED`, `DONE`, and timings | Detailed OS CPU/IO profiling |
| `docker buildx ls` | Configured builders and drivers | Detailed list of cache records |
| `docker buildx inspect` | Active builder, endpoints/drivers, supported platforms | Verifying all build inputs match |
| `docker buildx du` | Builder disk/cache usage when supported by version and driver | Per-`RUN` timings or root causes of cache misses |
| `docker image history` | Instructions/layers in the built image | Proof that a `RUN` actually executed in the latest build |
| `docker image inspect` | Image config, size, ID/digest/platform | Detailed build execution history |
| `docker system df` | Image/container/volume/build-cache disk usage on that Engine | Build progress or external builder caches |
| CI timing, metrics, traces | Wall-clock durations and runner/registry resource metrics | Per-instruction cache keys |

Some Buildx versions offer dedicated build history/record inspection features; use them only if supported by your setup and per your installed version's documentation.

**Cache pruning has broad impact.** `docker builder prune`, `docker buildx prune`, and `docker system prune` can wipe caches relied on by pipelines or teammates; `docker system prune` also affects other Docker objects. Never treat pruning as a default diagnostic step for slow builds. Before deleting cache, check the builder, blast radius, ownership, and recovery plan.

## 13. Security and Reproducibility When Optimizing Caches

### 13.1 Never Trade Correctness for a `CACHED` Label

If `RUN apt-get update` hits cache while package installation assumes fresh repository metadata, the build may miss desired security patches. Conversely, forcing a full rebuild on every commit wastes resources and increases load.

Balanced approach:

- Pin direct and transitive dependencies using appropriate lockfile mechanisms.
- Verify and govern base image tags/digests with a patch-update schedule.
- Group coupled update/install commands in the same `RUN` when package managers require synchronized indexes; control versions and sources.
- Run security scans and tests after updating dependencies or bases.
- Set cache lifetimes/refresh policies matching your risk tolerance.

### 13.2 Caching and Secrets

Never pass `ARG SECRET=...` or `ENV TOKEN=...` in a Dockerfile to supply private package-index credentials: values can leak in metadata, build logs, or history depending on usage. Under BuildKit, prefer:

```dockerfile
# Pattern example: command reads /run/secrets/repo_token as handled by your tooling.
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/install-private-deps --token-file /run/secrets/repo_token
```

This is an **illustrative pattern**, functional only when the image contains `install-private-deps` and the build command supplies the secret. CLI example passing a secret from an environment variable:

```bash
docker buildx build --secret id=repo_token,env=REPO_TOKEN -t private-app:demo .
```

The secret mount exists only during that `RUN` invocation via BuildKit and is not automatically committed into the output layer. However, **changing a secret's value does not automatically change the `RUN` step's cache key**: if outputs depend on the secret and must refresh deliberately, design an invalidation mechanism without exposing secret contents in `ARG` or logs.

Never export caches containing proprietary artifacts or sensitive data to uncontrolled registries or public scopes. Remote caches are part of your supply chain: secure write permissions, read permissions, cache provenance, and authentication.

### 13.3 Cache Poisoning and CI Permissions

Pipelines may handle builds from multiple branches, forks, or untrusted environments. If an untrusted branch can overwrite a shared cache reference imported by production builds, you risk pulling untrusted artifacts.

Apply these controls:

- Scope caches by branch and trust boundary; block untrusted workflows from writing to production caches.
- Enforce least-privilege registry permissions; keep write credentials out of public/untrusted jobs.
- Verify artifact and builder/CI provenance per policy.
- Never skip builds, tests, or security scans simply because layers reported `CACHED`.

Speed is **one part** of shipping accurate, traceable, secure images—never the sole goal.

## 14. Troubleshooting Table for Build Output

| Symptom | Possible cause | How to verify and improve |
| --- | --- | --- |
| Every build reruns `pip install` | `COPY . .` precedes `RUN`, lockfile changed, or builder drops cache | Find first missed step, separate dependency `COPY`, compare builder and inputs |
| Local `CACHED`, CI always `DONE 100s` | Ephemeral CI runner/fresh builder not importing remote cache | Check `buildx ls`, `--cache-from`, import logs, registry permissions |
| `load build context` takes tens of seconds | Huge context, artifacts/build outputs included | Check `.dockerignore`, `COPY`/context scope, auto-generated files |
| `load metadata` is slow | Registry/DNS/proxy/auth issues or missing platform | Check image source, network from builder, credentials |
| Editing README reruns CPU-heavy build step | README swept into an early `COPY . .` | Narrow `COPY` scope; place dependencies and compile ahead of unrelated files when valid |
| `RUN` not `CACHED` despite unchanged source | Updated base/tag, different args, switched builder, pruned cache | Compare digests, CLI flags, lockfiles, cache state; same command does not guarantee identical inputs |
| `RUN` missed yet package downloads were fast | Cache mount working effectively | Read logs: command reran while package manager used local cache |
| `RUN` is `CACHED` yet pipeline stays slow | Metadata, context, export/push, or CI overhead | Measure outside `RUN`, wall-clock, registry/network |
| `exporting layers` is slow | Oversized image/layers, weak I/O or push link | Multi-stage, inspect layer sizes, registry throughput |
| Multi-platform build is very slow | Compiler running under emulation, unshared per-platform cache | Check `--platform`, native builders, cross-compilation |
| `--no-cache` runs faster than expected | Cache mounts, package proxies, or cached base layers still help | Distinguish step cache from download/tooling caches |
| Added `--cache-from` yet zero hits | Missing ref, bad auth, import failure, cache key mismatch | Inspect import logs, cache ref, platform, base, and build args |
| `CACHED` shown while dependency has a newer patch | Cache does not track upstream updates automatically | Pin versions, schedule base/dependency updates, test and scan |
| BuildKit cache disk usage balloons | Multiple outputs/platforms, unmanaged retention | Inspect `buildx du`; set per-builder GC policy instead of indiscriminate pruning |
| Progress bar hides which step is slow | Build uses TTY progress or truncated logs | Rerun with `--progress=plain` and retain full CI logs |
| Source files missing from image despite fast build | `.dockerignore` over-excluded or incomplete `COPY` | Inspect context contents, Dockerfile `COPY`, and test running the image |
| Builds differ across machines despite same tag | Base tag shifted, differing platform, or unpinned dependencies | Record digests, lockfiles, platforms, and verify provenance |

## 15. An Eight-Step Optimization Workflow for Real Projects

Follow an 8-step diagnostic workflow:

1. **Define the goal:** cut CI wall-clock time, cut network traffic, shrink image size, or reduce builder load. Goals can differ.
2. **Capture readable logs:** enable `--progress=plain`; record the exact build command and timestamp.
3. **Record context:** builder/driver, Docker Engine, platform, Dockerfile, lockfile, base digest, cache source, and runner.
4. **Classify time spent:** metadata/context, build steps, export/cache export, external CI overhead.
5. **Find the first cache miss:** identify which input or parent changed before the expensive step.
6. **Fix one root cause:** separate `COPY`, refine `.dockerignore`, add a cache mount, configure cache import, or optimize compile tools.
7. **Re-measure:** using the same builder and inputs, compare steady-state builds with intentional source-only and dependency-only edits; track both wall-clock time and individual vertices.
8. **Preserve correctness and security:** pin dependencies, scan/test images, guard secrets and caches, and monitor deployed results.

### Quick Analysis Example

A build log highlights three lines:

```text
#4 [internal] load build context
#4 transferring context: 850MB 22.0s
#9 [build 4/6] RUN npm ci
#9 DONE 95.0s
#15 exporting to image
#15 DONE 27.0s
```

An inexperienced operator might immediately tweak `npm ci` because `95s` is the largest single number. A methodical engineer checks:

- Why is the context **850 MB**? Perhaps `node_modules` or `.git` is being copied.
- Does `RUN npm ci` show `CACHED` on an unchanged rebuild? If not, inspect the preceding `COPY` step.
- Did `exporting` take 27 seconds because the runtime image carries unnecessary artifacts, or due to I/O?
- If running on a fresh CI runner, is build cache being imported?

Often, simply moving `COPY package*.json` ahead of `RUN npm ci`, moving `COPY . .` afterward, and adding `node_modules/` to `.dockerignore` resolves most of the delay. Still, **re-measure** rather than assuming identical gains in every project.

## 16. Self-Check Questions

1. **Why enable `--progress=plain`?** To inspect every BuildKit vertex clearly, including `CACHED`/`DONE` states, durations, and metadata/context/export steps.
2. **What does `#8 CACHED` mean?** BuildKit reused that step's stored result instead of executing its command during the current build.
3. **What can cause `RUN pip install` to rerun after editing `app.py`?** A common cause is `COPY . .` placed before `RUN`; also check builder, base, args, and dependency inputs.
4. **Why should `COPY requirements.txt` precede `RUN pip install` while `COPY app.py` follows it?** So editing application code does not invalidate the dependency-installation cache when the dependency manifest is unchanged.
5. **Does changing a file's mtime necessarily make `COPY` miss cache?** No. Docker/BuildKit does not rely solely on mtime when computing relevant checksums.
6. **How does `RUN --mount=type=cache` differ from `CACHED`?** A cache mount lets tools reuse downloaded files when `RUN` executes; `CACHED` means `RUN` was skipped altogether by reusing a prior step result.
7. **Does `--no-cache` guarantee a completely cache-free environment?** No. Package-manager cache mounts, base images, and external caches may still exist.
8. **How can CI using fresh runners on every job achieve cache hits?** By storing and importing caches via a supported mechanism such as a registry cache, given compatible drivers and permissions.
9. **Is summing all vertex durations an accurate way to measure build time?** Not necessarily, because BuildKit executes independent vertices in parallel; measure overall wall-clock duration.
10. **Why can `--pull` cause multiple steps to rebuild?** The base image may pull updated content, altering the parent state of downstream steps.
11. **Does a cache hit prove an image is secure and has the latest dependencies?** No; maintain lockfiles, patch update schedules, and scans/tests.
12. **If exporting takes a long time even though every `RUN` is `CACHED`, what should you check?** Inspect layer sizes, output mode, registry/network performance, and disk throughput rather than editing `RUN`.
13. **If AMD64 builds fast yet ARM64 builds slowly, what should you inspect?** Builder/target platforms, QEMU emulation, native dependencies, and cross-compilation strategies.
14. **Why should you avoid running `docker system prune` just to inspect cache behavior?** It has a destructive broad scope, can wipe data/caches for other workloads, and slows future builds.
15. **What if a secret changes yet the `RUN` step stays `CACHED`?** Secret values do not automatically alter the cache key; design explicit invalidation without exposing secrets.
16. **When should you welcome a cache miss?** When real inputs changed, bases were patched, or dependencies updated—correctness and security outweigh cache hit percentages.

**Remember:** Read build output across **four zones**: *metadata/context → Dockerfile steps → cache outcomes → export*. Locate **the first cache miss** and **the true time-consuming steps**, then cross-check against the Dockerfile, builder, platform, and cache sources. True optimization means **reusing safely when inputs match, rebuilding accurately when inputs change**, while protecting CI performance, maintainability, and supply-chain security.
