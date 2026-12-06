# Distinguishing Build Cache from Package-Manager Cache

When running `docker build` a second time, you often see several steps print `CACHED` and the build finish very quickly. However, simply editing `requirements.txt` or `package-lock.json` causes the dependency-installation step to rerun and potentially redownload every dependency from the Internet. **Why does the package manager still redownload packages when Docker already has caching?**

The answer lies in two kinds of cache that have **different storage units and reuse rules**:

1. **Build cache**, managed by the Docker builder/BuildKit, **skips the entire build operation** when its corresponding inputs have not changed.
2. **Package-manager cache**, used by `pip`, `npm`, `apt`, Maven, Gradle, and others, **reuses previously downloaded packages or metadata** when the installation step actually has to rerun.

This lesson belongs to the **Build Optimization** chapter of the Docker module. Understanding the boundary between these two caches helps optimize Dockerfiles/BuildKit, cut build times and network traffic, control image size, know when dependencies must be refreshed for security patches, and diagnose differences between developer machines and CI/CD pipelines. This knowledge also applies when deploying images via Docker Compose and managing Docker Engine storage/cache.

## 1. Defining the Two Cache Layers

### 1.1. Build Cache: Reusing the Result of a Build Step

A Dockerfile describes image creation using instructions such as `FROM`, `COPY`, and `RUN`. BuildKit turns those inputs into a task graph and can record **the result of an executed task**. If the task and its input dependencies still match the cache key, the builder reuses the stored result instead of executing it again.

Example:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

When only `app.py` is edited, both `COPY requirements.txt .` and `RUN ... pip install` can be **reused from the build cache**. That means **`pip` is not invoked at all**, so whether pip has a download cache or not does not matter during this build.

BuildKit logs typically look something like:

~~~text
#5 [3/5] COPY requirements.txt .
#5 CACHED
#6 [4/5] RUN python -m pip install --no-cache-dir -r requirements.txt
#6 CACHED
#7 [5/5] COPY app.py .
#7 DONE
~~~

Step numbers and output formatting vary by builder and version. The keyword `CACHED` indicates **the builder skipped executing that step**.

### 1.2. Package-Manager Cache: Reusing Downloaded Data

When `pip install`, `npm ci`, or `apt-get install` **actually has to run**, the package manager can use:

- Previously downloaded packages, wheels, or tarballs in its cache.
- Still-valid HTTP responses, registry metadata, or package indexes.
- Auxiliary artifacts supporting dependency resolution (depending on the tool).

For instance, `pip` can use contents in `~/.cache/pip`; `npm` typically uses the `~/.npm` cache directory; `apt` can keep `.deb` packages in `/var/cache/apt/archives`. Exact paths depend on the image, user, configuration, and tool version.

Package-manager cache **does not mean the libraries are already installed**:

- `pip` uses its cache to speed up reinstallation, yet libraries are installed elsewhere (e.g., `site-packages`).
- `npm` keeps a tarball/content cache in `~/.npm`, yet runtime dependencies generally live in `node_modules`.
- `apt` stores downloaded packages in its cache; executables and libraries are installed into system directories.

Therefore, `RUN pip install` may have to rerun yet **not necessarily redownload every package** if a valid package-manager cache is present.

### 1.3. Summary Diagram

~~~mermaid
flowchart TB
    SRC["Dockerfile + base image<br/>requirements / lockfile / source"] --> BK["BuildKit: compute cache key"]
    BK --> HIT{"Build cache hit?"}
    HIT -->|Yes| REUSE["Reuse step result<br/>Do not run pip/npm/apt"]
    HIT -->|No| RUN["Execute RUN command"]
    RUN --> PKG["Package manager<br/>pip / npm / apt"]
    PKG --> FOUND{"Package present in<br/>package cache?"}
    FOUND -->|Yes| PC["Read stored artifact"]
    FOUND -->|No / expired| NET["Download from registry / mirror"]
    PC --> INSTALL["Install dependencies into<br/>build step filesystem"]
    NET --> INSTALL
    INSTALL --> RESULT["Build step result<br/>saved to build cache"]
    REUSE --> IMAGE["Final image"]
    RESULT --> IMAGE
    MOUNT["BuildKit cache mount<br/>--mount=type=cache"] -.->|"Provides cache directory<br/>across executions"| PKG
~~~

The diagram shows the logical flow: **the build cache is checked before the package-installation step runs**. BuildKit cache mounts act as the bridge giving the package-manager cache persistent storage **outside the final layer contents**, keeping it useful when a step's build cache invalidates.

## 2. Comparison Table: Both Called "Cache," Different Roles

| Criterion | Docker/BuildKit build cache | pip/npm/apt cache |
|---|---|---|
| Unit of reuse | Task result, filesystem snapshot, layer, or build metadata | Downloaded packages, wheels, tarballs, metadata/indexes per tool rules |
| What decides a cache hit? | Builder based on the instruction and relevant inputs | Package manager based on name, version, hash, URL, policy, and cache validity |
| On a cache hit | Skips executing the corresponding task | Task still runs, reducing network downloads / package resolution work |
| When lockfile/requirements change | `COPY` step and dependent tasks may miss cache | Unchanged packages can still be fetched from the package cache |
| Common location | Cache storage managed by the builder/BuildKit | Directories such as `/root/.cache/pip`, `/root/.npm`, `/var/cache/apt` |
| Persists automatically across `RUN`s? | Results are stored by the builder per its cache mechanism | **Not guaranteed** if cache resides only inside a filesystem layer or another step |
| Control commands | `docker build --no-cache`, `docker builder prune`, `docker buildx du` (builder-dependent) | `pip --no-cache-dir`, `npm cache`, apt settings, tool-dependent |
| Lifetime | Depends on builder, capacity, garbage collection, cache import/export | Depends on path, package validity, cleanup, and how the directory is mounted/persisted |
| Impact on final image | Selected build results can become image layers | Package download cache **can bloat the image** if left in a layer, unless separated properly |
| Reuse in CI | Requires local/persistent builder cache or external cache import | Must persist package-manager cache via cache mount or separate CI cache mechanism |

**Quick mnemonic:** *Build cache saves running the command; package-manager cache saves downloading/preparing packages when that command has to run.*

## 3. How BuildKit Decides Which Steps Must Rerun

### 3.1. Cache Keys Are More Than the Command Line

Simplified: a task's cache key depends on **the instruction**, **build arguments**, **consumed inputs**, **results of upstream dependent steps**, and relevant builder settings.

For `COPY requirements.txt .`, contents and relevant metadata of input files affect reuse. For `RUN pip install ...`, if the previous layer's result changes, the builder may need to re-execute the `RUN` step.

A common mistake: **BuildKit does not automatically check the latest content on the Internet to determine a `RUN` cache hit.** The command:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

can hit the cache when build inputs have not changed, even if the package repository has published newer packages. Thus, a build cache hit **does not prove** dependencies have the latest patches.

### 3.2. Dockerfile Changes Propagate by Dependency Order

Compare two ways to write a Python Dockerfile.

**Unoptimized approach:**

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN python -m pip install --no-cache-dir -r requirements.txt
CMD ["python", "app.py"]
~~~

When `app.py` changes, `COPY . .` changes; the subsequent `pip` installation step generally cannot reuse the prior result cache.

**Separating dependencies first:**

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
~~~

Editing `app.py` changes only the input to `COPY app.py .`; the library installation result **can be reused** if `requirements.txt`, the base image, and other inputs have not changed.

### 3.3. Cache Hit/Miss Scenarios Table

| Change | Build cache of `RUN pip install` in optimized Dockerfile | Is package-manager cache helpful? |
|---|---|---|
| Rebuild with nothing changed | Usually **hits**, `pip` does not run | Not accessed because the step is skipped |
| Edit only `app.py` in a `COPY` after install | Usually **hits**, `pip` does not run | Not needed |
| Edit `requirements.txt` | Likely **misses**, `pip` reruns | Yes, if valid cached packages remain available |
| Change base image or build architecture | Can invalidate cache for dependent steps | May help, though artifacts must match OS/ABI/architecture |
| Run `docker build --no-cache` | Forces skipping Dockerfile task cache for that build | **May still** use pip's cache mount if present; depends on builder |
| Use `pip install --no-cache-dir` | Does not disable Docker's build cache | Disables pip's download cache for that run |
| Run `docker builder prune` | Can delete build cache data within command scope | Builder-managed cache mounts may also be reclaimed |

Distinguish a `RUN` step **rerunning** from `pip` **having to redownload**. These are two independent questions; proper optimization cuts both costs in their respective scenarios.

## 4. Why Package Download Cache Sometimes Fails to Help Subsequent Builds

Suppose a Dockerfile contains:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install -r requirements.txt
~~~

`pip` normally stores HTTP responses, wheels, or packages in the executing user's cache directory. In a standard `RUN` step, that directory can become **part of the resulting filesystem layer**, enlarging the image. This creates two problems:

1. **The final image holds download data unnecessary at runtime.** Packages are already installed, so many cache files are useless for running the app.
2. **A cache-missed rebuild of that step does not automatically see the package download cache from the old layer.** If the builder branches from the state prior to package installation, the cache directory created by the previous install step is not naturally present in the new step's input filesystem.

A traditional workaround was `pip install --no-cache-dir` to **keep pip cache out of the layer**. While that makes the image leaner, when the install step reruns it **lacks pip's download cache** from earlier installs.

BuildKit solves this cleanly with **cache mounts**: storing package-manager cache in a location managed by the builder, **without baking that cache content into the image filesystem layer**.

## 5. BuildKit Cache Mounts: Bridging the Two Cache Layers

### 5.1. Syntax

BuildKit supports mounting a cache directory into a `RUN` instruction:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

When executing `RUN`, the builder mounts a cache directory at `/root/.cache/pip`, where `pip` can read and write downloaded content. **Cache mount contents are excluded from the `RUN` step's output layer**, while libraries installed into `site-packages` remain in the resulting image.

This yields two distinct benefits:

- On a **build cache hit**, `RUN` is skipped entirely.
- On a **build cache miss**, `pip` reruns yet can reuse previously downloaded packages sitting in the cache mount.

> A cache mount is an **acceleration** tool, not a mandatory persistent input. Builds must still succeed when the cache mount is empty, evicted, or missing desired entries.

### 5.2. Three Things to Distinguish in the pip Example

| Item | Where does it live after a build? | Needed in the runtime app image? |
|---|---|---|
| Result of `RUN pip install ...` | Output snapshot/layer reusable by BuildKit | Yes: the installed runtime libraries |
| pip package download cache | Cache mount at `/root/.cache/pip` managed by the builder | No; the image needs installed libraries, not wheel/HTTP caches |
| `requirements.txt` file | `COPY`ed into the build/image filesystem | Can be retained for auditing, though not always required to run the app |

In this lab, `python:3.12-slim` runs `pip install` as root at build time and switches to an appropriate runtime user later; if you switch to `USER 10001` **before** installation, adjust the cache path and directory permissions accordingly. Never apply `/root/.cache/pip` mechanically to every image.

### 5.3. Common Cache Mount Parameters

~~~dockerfile
RUN --mount=type=cache,id=pip-cache-lesson,target=/root/.cache/pip,sharing=shared \
    python -m pip install -r requirements.txt
~~~

| Option | Role |
|---|---|
| `type=cache` | Requests BuildKit to attach a cache region to `RUN` |
| `target=...` | Cache path exposed **inside the build process** |
| `id=...` | Cache identifier, enabling explicit sharing or isolation across steps/builds on the same builder |
| `sharing=shared` | Build steps can access the cache concurrently per builder concurrency rules |
| `sharing=locked` | Forces other steps to wait for exclusive access; suited to tools unsafe for concurrent writes |
| `sharing=private` | Allocates a separate cache under concurrent access, depending on builder allocation |
| `uid`, `gid`, `mode` | Sets permissions when the cache directory is newly created; useful for non-root builds |

When a cache mount omits `id`, the builder may default to using `target` as the identifier. Specifying `id` explicitly prevents accidental cache sharing between different projects or dependency sets; remember that the cache is scoped to the **builder**, not a Docker Engine named volume.

**Do not use a cache mount to store critical data**: it can be garbage-collected, pruned, or replaced at any time. Nor should build correctness depend on cache state: outputs must derive strictly from declared inputs.

## 6. End-to-End Lab with pip: Seeing Two Distinct Savings

This lab uses three Dockerfiles to observe:

1. A Dockerfile placing `COPY . .` too early, so editing app files invalidates the dependency-installation cache.
2. A Dockerfile separating `requirements.txt` first, so editing app code skips rerunning pip.
3. A Dockerfile with a cache mount: when pip must rerun, previously downloaded artifacts can be reused.

**Prerequisites:** Docker Engine running Linux containers, BuildKit enabled, and connectivity to the Python package index for initial downloads. Do not use secret caches or private packages in this lab. Create a `build-cache-lab` directory on the learner's machine; the sample files below are contents **created for practice**, not files belonging to this documentation repository.

### 6.1. Create Source Code and Dependencies

`requirements.txt`:

~~~text
requests==2.32.3
~~~

`app.py`:

~~~python
import requests

print("demo=v1")
print(f"requests-version={requests.__version__}")
~~~

`.dockerignore`:

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
logs/
dist/
build/
~~~

`.dockerignore` reduces unnecessary files in the build context and prevents stray edits from invalidating cache. Ignoring secret files does not replace secure build-time secret delivery workflows.

### 6.2. Dockerfile.naive — Easily Invalidated Step Cache

Create `Dockerfile.naive`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY . .
RUN python -m pip install --no-cache-dir -r requirements.txt

CMD ["python", "-u", "app.py"]
~~~

Build the first and second times:

~~~bash
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
~~~

Observe the second run: `RUN pip install` usually shows `CACHED`, so pip does not actually execute.

Edit `app.py`: change `demo=v1` to `demo=v2`, leaving `requirements.txt` untouched. Rebuild:

~~~bash
docker build --progress=plain -f Dockerfile.naive -t cache-lab:naive .
~~~

Because `COPY . .` includes `app.py`, the input to `COPY` changed. `RUN pip install` downstream has to rerun even though the package list did not change. This Dockerfile wastes the dependency-installation cache unnecessarily.

### 6.3. Dockerfile.layer — Optimized Copy Ordering

Create `Dockerfile.layer`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app.py .
CMD ["python", "-u", "app.py"]
~~~

Run:

~~~bash
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
~~~

Now edit only the `demo=...` line in `app.py` once more and rebuild:

~~~bash
docker build --progress=plain -f Dockerfile.layer -t cache-lab:layer .
~~~

Expected result: `COPY requirements.txt` and `RUN pip install` hit the **build cache**; only `COPY app.py` and steps depending on it need updating.

**Limitation of this approach:** if `requirements.txt` changes, the dependency-installation step itself must rerun. Because `--no-cache-dir` was used, pip kept no download cache in the image result; needed packages may have to be redownloaded.

### 6.4. Dockerfile.mount — Adding an External Package Download Cache

Create `Dockerfile.mount`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .

RUN --mount=type=cache,id=cache-lab-pip,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py .
USER 10001:10001
CMD ["python", "-u", "app.py"]
~~~

Build:

~~~bash
docker build --progress=plain -f Dockerfile.mount -t cache-lab:mount .
docker run --rm cache-lab:mount
~~~

The application prints the current `demo` value and the installed `requests` version.

To demonstrate the difference between the two caches, run **two consecutive builds forcing `RUN` to re-execute** via `--no-cache`:

~~~bash
docker build --no-cache --progress=plain -f Dockerfile.mount -t cache-lab:mount .
docker build --no-cache --progress=plain -f Dockerfile.mount -t cache-lab:mount .
~~~

In both runs, **Dockerfile step build cache is bypassed** due to `--no-cache`. However, the cache mount with `id=cache-lab-pip` can persist in the same builder and be used by pip. Therefore, the second run can show pip using cached packages/downloads or downloading less data.

Timing differences are **not guaranteed** to meet a specific threshold: they depend on network, pip cache state, HTTP headers, wheel availability, BuildKit garbage collection, selected builder, and system load. If the builder switched or cache was pruned, the cache mount may be empty.

**Minimum observations to distinguish:**

| Observation | Accurate interpretation |
|---|---|
| BuildKit log prints `CACHED` for the pip step | **Build cache hit**; pip did not run |
| BuildKit shows `RUN ...` executing, and pip reports using cache | **Build cache miss**, yet a **package-manager cache hit** for some artifacts |
| BuildKit runs pip and pip downloads over the network | Neither build cache nor package cache was used for those artifacts |
| The `requests` library is still present in the built image | The library **was installed into the image**, not merely sitting in the cache mount |
| Editing `app.py` does not re-trigger the pip step | Result of **Dockerfile ordering optimization**, not proof of pip cache effectiveness |

**Never conclude a cache mount worked merely because the second build was fast**: that run may simply have skipped the entire dependency step via BuildKit's step cache.

### 6.5. Clean Up Lab Images

Once finished and certain no other project uses them:

~~~bash
docker image rm cache-lab:naive cache-lab:layer cache-lab:mount
~~~

This removes only the lab image tags; build cache and cache mounts **may remain** in the builder to accelerate future builds. Do not run `docker builder prune` on a shared workstation solely for testing, as it can wipe caches helpful to other projects.

## 7. npm: Distinguishing npm Cache, node_modules, and Docker Layers

With Node.js, three things are frequently confused:

- **`node_modules`**: the installed package tree used to run the Node program or perform a build. When installed in a Dockerfile step and not removed, it belongs to the corresponding layer/stage output.
- **npm cache**, typically at `/root/.npm` when running as root: stores package manager downloads to speed up reinstallation. It is not a directly runnable substitute for `node_modules`.
- **BuildKit instruction cache**: if `RUN npm ci` is reused, npm does not execute and needs no npm cache.

A solid structure:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=cache,id=npm-cache-lab,target=/root/.npm \
    npm ci --cache /root/.npm --no-audit --no-fund

COPY . .
CMD ["node", "server.js"]
~~~

This example assumes the project has a valid `package.json`, `package-lock.json`, and `server.js`; `npm ci` **requires a valid lockfile matching `package.json`**. If the project has only `package.json`, generate and commit a lockfile first using your project's dependency-management workflow.

With the Dockerfile above:

1. Editing only `server.js`: downstream `COPY . .` changes, while `npm ci` can come from the build cache.
2. Editing `package-lock.json`: `npm ci` must rerun to synchronize dependencies, yet tarballs for unchanged packages can come from `/root/.npm`.
3. Passing `npm ci --offline` is safe only when you are sure the cache holds **all** required packages; it is not a sensible default for builds that must succeed with an empty cache.

`npm ci` also cleanly recreates `node_modules` from the lockfile; hence **mounting a volume or cache mount over `node_modules` itself is not equivalent to caching npm downloads** and can cause unwanted discrepancies between builds, especially with native modules or architecture changes.

A `.dockerignore` should exclude host `node_modules` to avoid overwriting or polluting in-image installs with host files:

~~~text
node_modules
.npm
.git
.env
dist
coverage
~~~

When using multi-stage builds, carry only runnable artifacts or production dependencies into the final stage. npm caching speeds up builds; multi-stage builds **reduce runtime image contents**. Those are two distinct goals.

## 8. apt: Operating System Package-Manager Cache

With Debian/Ubuntu images, distinguish at least two areas:

- **`/var/lib/apt/lists`:** package indexes/metadata from repositories.
- **`/var/cache/apt/archives`:** downloaded `.deb` files, if apt/image policies allow retaining them.

A basic Dockerfile:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Combining `apt-get update` and `apt-get install` in the **same `RUN`** avoids cases where reusing a cached `update` layer leaves stale index metadata for an install step. Deleting apt lists from the output layer usually trims image size.

When using BuildKit cache mounts for apt, you can configure:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

# Some Debian Docker images include a hook that deletes .deb files after install.
# Configure apt to keep downloaded packages in the cache mount.
RUN rm -f /etc/apt/apt.conf.d/docker-clean \
    && printf '%s\n' \
       'Binary::apt::APT::Keep-Downloaded-Packages "true";' \
       > /etc/apt/apt.conf.d/keep-cache

RUN --mount=type=cache,id=apt-archives-bookworm,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=apt-lists-bookworm,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl
~~~

Here:

- `apt-get update` still executes **whenever this `RUN` step runs**; a cache mount does not unconditionally bypass index checks.
- `sharing=locked` helps because apt manages locks/databases and concurrent processes should not mutate the same cache simultaneously.
- `.deb` packages stay in the cache mount when apt is configured accordingly; they **do not belong to the output layer**.
- Installed packages—such as the `curl` binary and CA certificates—**reside in the runtime image**, because they are the intended output of `RUN`.

**Warning:** if BuildKit reuses the entire `RUN` step, `apt-get update` **does not run**, even if repositories updated upstream. Cache mounts **do not** replace rebuild schedules, base image updates, and version/patch management.

Putting indexes in a cache mount can reduce transfer overhead, yet stale/corrupt index caches or upstream repository changes can also cause errors. Builds must work when the cache mount is empty; when metadata errors occur, inspect indexes, keyrings, repository sources, system clocks, and network connectivity before wiping the entire builder cache.

## 9. Build Cache, Cache Mounts, and CI/Registry Cache: Three Scopes

On a personal workstation, BuildKit cache usually belongs to the **active builder**. In CI/CD, each job may run on an ephemeral runner; unless a builder is persisted or external cache is imported, steps build from scratch.

Certain Buildx configurations can **export/import build cache** via a registry or other backend:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/app-buildcache:main \
  --cache-to type=registry,ref=registry.example.org/team/app-buildcache:main,mode=max \
  -t registry.example.org/team/app:1.0.0 \
  --push .
~~~

This is an **illustrative syntax template**, not a runnable command without a real registry, credentials, and write permissions. Exporter/cache support and `mode=max` depend on the builder/driver; check your CI environment before adopting it.

Understand the scope of each cache type:

| Cache type | Common way to reuse across environments | Key limitation |
|---|---|---|
| Build cache in a local builder | Retain the builder and cache store across builds | Fresh builders or garbage collection wipe the cache |
| Build cache exported to a registry/CI backend | `--cache-to` and `--cache-from` when driver supports them | Depends on registry permissions, cache source trust, and exporter config |
| Package-manager cache in a BuildKit cache mount | Reuse the same builder, cache ID, and path | **Not automatically exported** alongside layer cache export |
| CI cache external to Docker build | Save/restore cache directories or use persistent builders per CI platform | Must design paths, permissions, and keys per platform; avoid unsafe sharing |
| Image layers on a registry | Pull images or pin base images by digest | Pulling an image is not equivalent to caching pip/npm directories |

**Common pitfall:** exporting build cache with `--cache-to` can help a fresh runner **skip the dependency-installation step** if the cache key matches. Yet when that step invalidates, **do not assume pip/npm caches in `RUN --mount=type=cache` were automatically exported along with it**. Persisting package caches across fresh runners requires a dedicated mechanism supported by your builder/CI platform.

### 9.1. Size, Time, and Storage Cost of Caching

Caches consume resources too:

- Large caches speed up builds yet consume local disk or registry storage.
- Cache export/import consumes bandwidth and transfer time; for small projects, overhead may outweigh savings.
- Overly broad caching across unrelated projects or architectures increases artifact confusion and complicates cleanup.
- Aggressive pruning saves temporary disk space yet forces subsequent builds to slow down and redownload data.

Monitor usage:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` reports cache usage for the selected builder if supported by your Buildx version; do not equate it with total Docker Engine disk usage. Cache scope and accounting vary by driver and snapshotter.

## 10. Cache Optimization Must Never Break Reproducibility or Security

### 10.1. Cache Is an Optimization, Not a Source of Truth

A sound build must work properly **without cache**. If a build succeeds only because a cache mount happens to contain a file created during an earlier run, you have introduced an implicit dependency and broken reproducibility.

Avoid patterns like:

~~~dockerfile
# Improper: assumes the cache always holds a pre-built file
RUN --mount=type=cache,target=/cache \
    cp /cache/private-build-output /usr/local/bin/app
~~~

If `/cache/private-build-output` does not exist on a new builder, the build fails. Input artifacts must come from source, a package registry with verified versions/hashes, or an explicitly declared build stage.

Helpful rules:

1. **Pin dependency versions and commit lockfiles** where supported by the ecosystem; in Python, combine constraints or hashes to lock contents.
2. **Pin base images by digest** for tightly controlled builds; establish a periodic workflow to update verified digests rather than relying on mutable tags.
3. **Test builds with an empty cache** in a controlled environment to catch hidden dependencies.
4. **Verify external cache sources:** never import caches from untrusted registries or runners into sensitive release pipelines.
5. **Keep build secrets isolated** from caches, logs, and images; use BuildKit secret mounts or SSH mounts rather than `ARG` or `COPY` to embed keys.

### 10.2. Why Can Caching Hide New Security Patches?

Suppose a Dockerfile contains:

~~~dockerfile
FROM python:3.12-slim
RUN python -m pip install some-package
~~~

On a build cache hit, `pip install` does not rerun, so it never checks the index for newer releases. Forcing a rerun without pinned versions means the same Dockerfile may pull a different version on another day. Two opposing risks emerge:

- **Caching preserves old vulnerable versions** if workflows neither update inputs nor deliberately rebuild.
- **Unpinned versions make builds hard to reproduce** even after clearing cache.

The fix is not running `--no-cache` permanently, but **dependency lifecycle management**: tracking patches, updating lockfiles/base digests deliberately, running SBOM/vulnerability scans, and deploying new images when criteria are met.

### 10.3. Never Put Secrets into Package Cache

Installing packages from a private registry may require a token. If that token is embedded in a URL, copied into an image config file, or printed to logs, it can leak through history, image layers, or caches.

Use build-time secret mechanisms to supply credentials **only while the required task executes**. Do not turn a cache mount into token storage; caches may be reused, shared, or retained by the builder. When fetching private packages, also evaluate whether the cache holds sensitive contents and apply cache isolation across teams/projects.

### 10.4. Optimizing Image Size Differs from Optimizing Build Time

A cache mount can **cut dependency download times** without shrinking the installed libraries inside the image. Conversely, a tiny image built with multi-stage builds is not necessarily fast to build if compilation must rerun from scratch.

| Goal | Appropriate tool |
|---|---|
| Avoid rerunning dependency install on source-only edits | Dockerfile ordering, `COPY` lockfiles first, build cache |
| Cut network traffic when dependencies change | BuildKit cache mount targeting the package-manager cache path |
| Shrink runtime image size | Multi-stage builds, omitting build tools/stray files, `.dockerignore`, right base image |
| Reduce cold-runner overhead in CI | Cache export/import or persistent builders, verified by measurement |
| Receive patches while staying reproducible | Version pinning, lockfiles, digests, rebuild schedules, and security checks |
| Lower disk-exhaustion risk | Monitor build cache, images, volumes, and establish garbage-collection policies |

## 11. Diagnosing Common Misconceptions

| Symptom | Likely cause | How to check / fix |
|---|---|---|
| Editing `app.py` reruns `pip install` | `COPY . .` appears before `RUN pip` | Separate `COPY requirements.txt` and install before `COPY app.py` |
| BuildKit logs `CACHED` yet pip did not report using cache | The pip step **was skipped** | That is task caching, not a pip execution hitting package cache |
| Running `--no-cache` yet pip still reports cached packages | `--no-cache` does not necessarily clear BuildKit cache mounts | Inspect `RUN --mount=type=cache`, builder, and cache ID |
| `pip install --no-cache-dir` does not slow down the second Docker build | BuildKit can still cache the entire `RUN` step | Distinguish pip's flag from Docker builder's step cache |
| Editing requirements makes pip redownload everything | Missing cache mount, GC'd cache, or switched builder | Use a cache mount; verify path, ID, and valid cached packages |
| Image remains large despite cache mount | Installed artifacts/libraries are large or extra files exist in other layers | Use multi-stage builds, `.dockerignore`, inspect image history |
| `npm ci` runs yet fails for missing lockfile | `npm ci` requires a synchronized lockfile | Generate/commit the lockfile before building; do not substitute cache |
| Mounting `node_modules` gives unexpected results | Caching the installed tree instead of package downloads | Mount `~/.npm` for the right user and use `npm ci` |
| apt build uses stale package lists | `RUN` hit the build cache while external repository changed | Manage rebuild schedules/base images; ensure `apt-get update` runs when needed |
| apt cache mount fails to retain `.deb` files | Image has a post-install cleanup hook | Check apt config and mount path; avoid haphazard system edits |
| `docker buildx du` reports different numbers than `docker system df` | Different builder/cache scopes and data categories measured | Identify selected builder, storage backend, volumes, and images |
| CI still redownloads packages despite `--cache-to` | Remote layer cache export does not automatically carry cache mount contents | Configure dedicated CI cache mount/persistence or ensure build cache hits |
| Disabling cache produces a different build result | Unpinned versions, hidden dependencies, changed registry | Inspect lockfiles, base digests, package sources, and build inputs |

### 11.1. Ordered Diagnostic Workflow

When a build suddenly slows down, ask:

1. **Which step is rerunning?** Use `docker build --progress=plain` and inspect `CACHED` lines or task outputs.
2. **Which input caused the cache miss?** Check `COPY`/`RUN` ordering, lockfiles, build args, base image, and build context.
3. **Did the package manager run at all?** If `RUN` was cached, do not waste time debugging pip/npm's cache.
4. **When the tool ran, where was its cache?** Check user, `HOME`, cache path, `RUN --mount=type=cache`, and cache ID.
5. **Are you using a different builder?** Workstations, Docker Desktop, CI runners, and Buildx builders can each have isolated caches.
6. **Do you need fresh data for patches?** Check dependency versions, lockfiles, base image digests, and refresh workflows.
7. **Is the bottleneck time or disk?** Measure build duration, network transfer, image size, and cache size to target the right fix.

Never run a broad command like `docker system prune -a --volumes` just to "fix cache." Broad cleanup deletes images and volumes used by other projects. Prune cache selectively only after verifying ownership and impact.

## 12. Synthesis Exercise and Completion Criteria

**Scenario:** A project has a Python API and a Node.js frontend. The Docker BuildKit pipeline currently takes a long time when developers edit only application logic; when a small dependency changes, both pip and npm redownload many packages. The team plans to add cache mounts, export build cache to a registry, and auto-wipe cache nightly. Design an optimization workflow that still preserves build reproducibility and supply-chain controls.

Complete and record the following evidence:

| Step | Action | What to explain |
|---|---|---|
| 1 | Sketch the pipeline from `COPY requirements.txt` to `RUN pip install` and `COPY app.py` | Which inputs determine the cache key of the pip step? |
| 2 | Build the naive Dockerfile twice, then edit only `app.py` | Why does `RUN pip` rerun even though requirements did not change? |
| 3 | Build the optimized Dockerfile, edit `app.py`, read `CACHED` logs | Which type of cache saved time this round? |
| 4 | Add `RUN --mount=type=cache` for pip, force rerun with `--no-cache` | Why can pip still reuse previously downloaded packages? |
| 5 | Design a Node Dockerfile using `COPY package-lock.json` and `npm ci` | Distinguish `node_modules`, npm cache, and build cache |
| 6 | Review the apt example with `sharing=locked` | Why does an apt cache mount need concurrency protection and still run update? |
| 7 | Propose caching for fresh CI runners | When is remote build cache sufficient, and when must package-manager cache be stored separately? |
| 8 | Measure before/after results via time, logs, and size | Prove benefits quantitatively rather than relying on how fast the build feels |
| 9 | Test a clean build in a controlled environment | Does the image still build and work when package cache is empty? |
| 10 | Evaluate security policies | Are dependencies pinned? Are any secrets exposed in layers, caches, or logs? |

**Self-assessment questions:**

- **Does BuildKit printing `CACHED` for `RUN npm ci` mean npm is using its npm cache?** No. The Dockerfile task was skipped; npm did not execute.
- **Why can changing a lockfile force rerunning package installation without redownloading every package?** The package-manager cache can retain valid artifacts if stored appropriately.
- **Are `pip install --no-cache-dir` and `docker build --no-cache` the same?** No. One controls pip's cache, while the other controls caching of Dockerfile build steps.
- **Does `RUN --mount=type=cache` cause the cache directory to appear in the final image?** No, mounted contents are not committed into the output layer; properly installed libraries still enter the image.
- **Why is persisting only `node_modules` between two builds insufficient?** It is an already-installed tree that may not match the lockfile, OS/architecture, or a clean install state. npm's tarball cache and `npm ci` work differently.
- **Does remote build cache automatically carry all pip cache mount contents?** No. Check support and design dedicated package cache persistence when needed.
- **Why might a rebuild be needed even when Docker caches everything?** Dependencies or base images may have patches; caching does not automatically detect upstream registry changes.
- **Must a build succeed when caches are empty?** Yes. Caching is a performance optimization, not a required input or authoritative artifact source.

Once you distinguish **"did the builder run this step?"** from **"when the step ran, did the package manager have to redownload artifacts?"**, you have grasped the two most important cache layers in Dockerfile optimization. Combining step ordering, BuildKit cache mounts, lockfiles/digests, multi-stage images, and CI cache policies delivers faster builds while maintaining control over size, reproducibility, and security when deploying applications with Docker Compose.
