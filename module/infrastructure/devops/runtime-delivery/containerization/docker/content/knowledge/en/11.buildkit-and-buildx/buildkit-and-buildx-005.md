# Cache Mounts for Reusing Data During Builds

When building a Docker image, many `RUN` steps repeatedly download the same data: npm packages, Python wheels, Go modules, APT indexes, or Maven artifacts. Docker/BuildKit can skip an entire step if the **layer cache** is still valid. However, when a step must re-run, we still want to **reuse previously downloaded files** instead of fetching everything from scratch. That is the purpose of a **BuildKit cache mount**, declared via `RUN --mount=type=cache` in a Dockerfile.

Cache mounts speed up builds, reduce traffic to package registries/repositories, and keep package download caches from becoming an unwanted part of the runtime image. Still, a cache is not guaranteed to persist forever, is not a place to store secrets, and does not mean layer cache will always be reused.

This lesson belongs to the **BuildKit and Buildx** chapter of Docker. The topic directly connects to Dockerfiles, images/layers, BuildKit builders, Buildx, build optimization, supply-chain security, resource limits, and deploying images via registries or Docker Compose.

After this lesson, you will be able to:

- Distinguish **layer cache**, **cache mounts**, **external exported/imported build cache**, and **runtime container volumes**.
- Use `RUN --mount=type=cache,target=...` to cache intermediate build data.
- Select appropriate `id`, `sharing=shared|locked|private`, `uid`, `gid`, and `mode`.
- Author Dockerfiles using cache mounts for pip, npm, and APT; understand why different package managers require different configurations.
- Verify cache reuse via logs/timing and explain behavior in CI, fresh builders, or after cache pruning.
- Identify risks regarding reproducibility, sensitive data, cache poisoning, disk usage, and concurrent builds.

## 1. Why Are Cache Mounts Needed When Layer Cache Already Exists?

Consider this step:

~~~dockerfile
COPY requirements.txt .
RUN pip install -r requirements.txt
~~~

If the inputs and cache-relevant configuration of `RUN` do not change, BuildKit can reuse the prior build result: **never running pip** and downloading nothing. Yet when `requirements.txt` changes, the dependency installation step must re-run. Without a download cache, pip may re-download many packages that did not actually change.

With a cache mount:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
~~~

When the `RUN` step has to re-execute, pip can look up previously downloaded files in `/root/.cache/pip` from earlier builds sharing that cache. The step still checks and installs dependencies per the updated list, but does not necessarily have to download every artifact again.

~~~mermaid
flowchart TD
    A["Build Dockerfile"] --> B{"Is RUN layer cache valid?"}
    B -->|Yes| C["Reuse layer result; skip RUN"]
    B -->|No| D["Re-run RUN with cache mount"]
    E["Cache mount from prior builds"] --> D
    D --> F{"Needed packages in valid cache?"}
    F -->|Yes| G["Reuse previously downloaded files"]
    F -->|No| H["Download from package repository"]
    G --> I["Install dependencies and produce build result"]
    H --> I
~~~

These two cache tiers are distinct and **complement** each other:

| Characteristic | Layer cache | Cache mount |
| --- | --- | --- |
| When is it used? | Can skip an entire valid build step | Helps **steps that must re-run** |
| Data stored | Snapshot/result of a build step | Cache directory used by tools inside `RUN` |
| How it works | Managed automatically by BuildKit from inputs/cache keys | Explicitly declared via `RUN --mount=type=cache` |
| Example | Skip `npm ci` when lockfile hasn't changed | npm reuses downloaded package tarballs if `npm ci` re-runs |
| Automatically part of final image? | Step output can belong to the image | **Cache mount contents are not auto-committed** to image layers |
| Guaranteed to persist forever? | No | No |

In short: **layer cache reduces how often commands run; cache mounts reduce the work done when commands do run**.

## 2. How Does a Cache Mount Work?

BuildKit creates or reuses a cache storage area and **mounts it at the target path inside the `RUN` step's filesystem**. While the command executes, the package manager reads and writes there. Once the step completes, filesystem changes outside the mount become part of the image layer, whereas contents **inside the cache mount** stay in the builder-managed cache.

Example:

~~~dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

The output of `npm ci` splits into two parts:

- Dependencies installed into `node_modules` (assuming that path is not mounted) belong to the build result filesystem for runtime or later stages.
- Downloaded npm tarballs/cache written to `/root/.npm` live in the **cache mount**; those files are not automatically packaged into the image just because `npm ci` fetched them.

~~~mermaid
flowchart LR
    A["RUN npm ci"] --> B["/app/node_modules"]
    A --> C["/root/.npm"]
    B --> D["Filesystem diff for RUN step"]
    C --> E["BuildKit cache mount"]
    D --> F["Image or next stage"]
    E -.->|"Reused in another build"| A
~~~

**Important:** a cache mount exists only in the build context. It is not a named volume for `docker run`, not a host bind mount by default, and has no guaranteed user-readable host path on Docker Desktop for Windows/macOS. Actual storage location depends on the builder and driver.

### 2.1. Cache Mounts Are Not Durable Storage

BuildKit may evict cache entries via garbage collection, when `buildx prune` is invoked, or when a builder is removed/replaced. An ephemeral CI runner often starts with an empty cache mount. Therefore, **a correct build must succeed even with an empty cache**, provided the required dependency sources remain reachable.

Never place a sole config file, required output artifact, or mandatory source file inside a cache mount assuming it will always be there on the next build. A cache mount is a **performance optimization**, not a primary data store.

## 3. Syntax of RUN --mount=type=cache

Common syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/path/to/cache \
    command
~~~

This is Dockerfile frontend syntax handled by BuildKit. `# syntax=docker/dockerfile:1` at the top of the Dockerfile selects a compatible Dockerfile frontend; the environment's Docker/Buildx version must still support the feature.

Key parameters:

| Parameter | Meaning | Example / note |
| --- | --- | --- |
| `type=cache` | Selects cache mount type | Required in the mount clause |
| `target` (or `dst`) | Cache path inside the `RUN` step | `target=/root/.cache/pip` |
| `id` | Identifier for reusing the cache area | `id=python-pip-downloads`; defaults relative to `target` |
| `sharing=shared` | Allows multiple steps/builds to access the same cache concurrently | Default; only safe for concurrency-aware tools |
| `sharing=locked` | Forces writers to take turns waiting on a lock | Useful for APT |
| `sharing=private` | Uses a separate cache on concurrent writes to avoid contention | Trades higher disk usage |
| `uid`, `gid` | Numeric owner when creating a new cache directory | Useful when `RUN` executes as non-root |
| `mode` | Permissions of a newly created cache directory | E.g., `mode=0755` |
| `ro` / `readonly` | Read-only mount when only reading without writing cache | Unsuitable for tools that must update cache |

Explicit configuration example:

~~~dockerfile
RUN --mount=type=cache,id=python-pip-downloads,target=/root/.cache/pip,sharing=shared \
    python -m pip install -r requirements.txt
~~~

**The target path must match what the tool uses.** If pip writes cache to `/home/app/.cache/pip` while the Dockerfile mounts `/root/.cache/pip`, the mount may have virtually no effect. Check the package manager's environment variables and cache settings.

### 3.1. Role of `id`

`id` names the cache area within the builder's scope, allowing appropriate steps to share a cache instead of creating hard-to-track per-target areas.

~~~dockerfile
RUN --mount=type=cache,id=team-app-npm,target=/root/.npm \
    npm ci
~~~

Choose meaningful IDs to avoid accidentally sharing caches across incompatible ecosystems or groups at different trust levels. Do not embed secrets in an ID. Having the same ID **does not mean** two builders on different machines share data: cache state belongs to each builder unless shared/exported separately.

### 3.2. Choosing the Right `sharing` Mode

| Mode | Expected behavior | When to consider |
| --- | --- | --- |
| `shared` | Multiple builds can use the same cache area concurrently | Cache is safely managed by the package manager under concurrency |
| `locked` | Subsequent writers wait until the current writer finishes | APT or tools using databases/locks that cannot handle concurrency |
| `private` | Allocates a separate write area under contention | Tool does not support sharing; trades reuse for disk space |

`shared` is not automatically safe for every package manager. If parallel builds corrupt cache or throw file-lock errors, consult the tool's documentation and switch to `locked` or `private` rather than wiping caches repeatedly.

### 3.3. UID/GID and Non-Root Execution

Alpine example using user `10001`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /home/appuser \
    && chown 10001:10001 /home/appuser

USER 10001:10001
RUN --mount=type=cache,id=demo-nonroot-cache,target=/home/appuser/.cache,uid=10001,gid=10001,mode=0755 \
    sh -c 'echo "cache entry" > /home/appuser/.cache/example.txt'

CMD ["id"]
~~~

`uid`/`gid`/`mode` apply when the cache directory is first created. They **do not guarantee automatic ownership changes on pre-existing files** in a reused cache. If you change an application's UID between builds, audit old ownership and consider using a new cache ID for the new permission policy.

## 4. Main Hands-On Lab: Cache Mount for pip

Create directory `pip-cache-lab` containing three files:

~~~text
pip-cache-lab/
├── Dockerfile
├── requirements.txt
└── app.py
~~~

`requirements.txt` (illustrative pinned version for the experiment; real projects must review and pin dependencies per policy):

~~~text
idna==3.10
~~~

`app.py`:

~~~python
import idna

print("IDNA version:", idna.__version__)
print("ASCII:", idna.encode("ví-dụ.vn").decode("ascii"))
~~~

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt ./

# Cache pip's downloaded artifacts without embedding the cache in the image.
RUN --mount=type=cache,id=pip-cache-lab,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py ./
CMD ["python", "app.py"]
~~~

Build:

~~~bash
docker buildx build --progress=plain --load -t pip-cache-lab:1 .
docker run --rm pip-cache-lab:1
~~~

For a builder targeting a single platform, `--load` loads the built image into Docker Engine's image store for `docker run`. On some drivers/setups, `docker build` or `docker buildx build` may auto-load images; `--load` is specified explicitly for clarity in this experiment. This lab does not build multiple platforms at once.

### 4.1. What Test Proves the Cache Mount Helps?

1. **First build:** if the builder lacks cached layers/files, the pip step downloads and installs packages from the index.
2. **Rebuild with unchanged files:** BuildKit can reuse the cached layer directly, so pip **never runs**. This proves layer caching, not cache mount reuse.
3. **Force the pip step to re-run:** make a controlled change to the dependency list or bypass layer cache while keeping the builder and cache mount. Observe the package manager reusing previously fetched artifacts.
4. **Compare timing and logs:** use `--progress=plain`, record runtime and download output if needed. Speed depends on the registry, network, pip version, and cache state.

Example forcing step re-execution:

~~~bash
docker buildx build --progress=plain --no-cache --load -t pip-cache-lab:2 .
~~~

`--no-cache` instructs BuildKit not to reuse regular **layer cache** for the steps; the cache mount can still be leveraged if data remains on the same builder. However, pip also performs revalidation and not every artifact is always reused, so **no fixed speedup ratio can be guaranteed** on the second run.

Then run:

~~~bash
docker run --rm pip-cache-lab:2
docker image inspect --format '{{.Size}}' pip-cache-lab:1
docker image inspect --format '{{.Size}}' pip-cache-lab:2
~~~

Both images should have very similar sizes; cache mount contents are not added to image layers. **The main thing to compare** is the download work skipped when pip executes, not always a difference in size between the first and second images.

### 4.2. Why Not Use `--no-cache-dir` with a pip Cache Mount?

The pip option:

~~~bash
python -m pip install --no-cache-dir -r requirements.txt
~~~

disables pip's normal download/build cache. If you **mounted** `/root/.cache/pip` specifically to reuse pip cache across builds, passing `--no-cache-dir` defeats that goal. Both strategies can make sense in different contexts:

| Strategy | Advantage | Limitation |
| --- | --- | --- |
| No mount, `pip --no-cache-dir` | Avoids storing download cache inside image layers | Re-running install may re-download many packages |
| `RUN` creates and cleans cache in the same step | Keeps pip cache out of the final layer | Cache cannot be reused on future runs |
| BuildKit cache mount + pip cache enabled | Neither commits cache into image nor loses reuse across builds | Requires managing builder/cache/permissions/CI |

When optimizing **repeated build times**, a cache mount is worth trying. When building images in environments that do not retain builder cache, the benefit may be smaller.

## 5. Cache Mount for npm

In a Node.js project that already has `package.json` and `package-lock.json`, the Dockerfile can separate dependency installation from copying source code:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=cache,id=myapp-npm-cache,target=/root/.npm \
    npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

In this example:

- `npm ci` uses the lockfile to install dependency versions per project declaration.
- `/root/.npm` is npm's package download cache when running as root in this image; cache mount data is not automatically committed into the layer.
- `node_modules` resides at `/app/node_modules` and **is installed into the filesystem layer**, because the application needs it at runtime.
- `COPY src/` is placed after dependency installation so ordinary source edits do not invalidate the `npm ci` layer cache.

This example is **for a Node.js project that already has a lockfile and source code**, not a snippet that runs on its own without those files. If the package manager runs as non-root and caches in another home directory, update `target` and permissions accordingly. If a frontend build only needs `node_modules` in the builder stage, use a multi-stage build to copy final artifacts to a runtime stage instead of shipping all build dependencies.

**Do not confuse download cache with `node_modules`:** if you mount `/app/node_modules` as a cache mount without copying/installing dependencies into the image result, runtime will lack modules. Choose `target` only after understanding which outputs belong in the **final artifact** and which only accelerate the build.

## 6. Cache Mount for APT: Why Use `sharing=locked`?

APT maintains multiple data files and uses internal locks. Running two APT operations concurrently against a shared cache can cause contention. Hence Docker documentation commonly shows APT with `sharing=locked`.

Debian example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

# Some Docker base images delete apt cache after install;
# remove that policy if intentionally reusing cache via a cache mount.
RUN rm -f /etc/apt/apt.conf.d/docker-clean

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates
~~~

Key points:

1. `/var/cache/apt` stores `.deb` packages; `/var/lib/apt` holds state/index metadata.
2. `sharing=locked` forces steps/builds writing to the same cache to wait for each other, reducing contention.
3. Some base images include `docker-clean` to auto-delete APT cache after installs; when using a cache mount, understand and adjust this policy.
4. `apt-get update` and `apt-get install` should remain in the same step so the index used during install matches the repository state at build time.
5. Installed packages remain part of the image filesystem; only data at the cache mount paths stays outside the layer.

This example optimizes **caching across builds on a builder**, not a recommendation to skip security updates. Builds need policies for updating base images, package repositories, and dependencies; stale cached data must never replace verifying valid packages.

If the sole goal is a **small image** and the builder does not retain cache, cleaning the APT index in the same `RUN` may suffice. When intentionally using a cache mount, you cannot wipe the cache mount path and still expect future builds to reuse it.

## 7. Cache Mounts for Other Ecosystems

The same principle applies to tools with clear cache directories:

| Ecosystem | Common cache | Runtime output to distinguish |
| --- | --- | --- |
| Go modules | `/go/pkg/mod`, build cache under `GOCACHE` | Compiled binary or source/runtime artifact |
| Rust/Cargo | `/usr/local/cargo/registry`, `/usr/local/cargo/git` | Binary in `target` or copied to runtime stage |
| Maven | `/root/.m2/repository` | Application JAR/WAR artifact |
| Gradle | `/root/.gradle/caches` | Built JAR/distribution |
| pip | `/root/.cache/pip` under root and default config | Installed packages in the environment |
| npm | `/root/.npm` under root and default config | `node_modules` or bundler output |

Maven example for a project with `pom.xml`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B dependency:go-offline
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B package
~~~

Both `RUN` steps with the same `target` share the Maven cache within the builder. **Note:** this is only an illustrative **build stage** for a real Maven project; a complete Dockerfile still needs a runtime stage, artifact copy, entrypoint, and tests.

Do not blindly reuse the same cache ID across toolchain versions or platforms that can produce incompatible files. If a project builds both `linux/amd64` and `linux/arm64`, decide which caches are architecture-dependent, how to separate IDs/builders, or how to scope per-platform caching to avoid reusing wrong artifacts.

## 8. Builders, Buildx, and Cache Scope Limits

`docker buildx` can operate multiple builders, such as `docker`, `docker-container`, or remote builders. Cache mounts are managed by **the builder executing the build**, and do not automatically become a "global volume" shared across all machines and runners.

Verify:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

These commands reveal the Buildx version, builder list, and status of the selected builder. If you switch to a new builder or a completely different CI runner, the cache mount may be empty even with identical image tags and Dockerfiles.

### 8.1. Cache Mounts vs. External Cache Export/Import

Buildx supports exporting/importing **build cache** via backends like `registry` or `local`, when supported by the environment and driver. Illustrative CI idea with a trusted registry:

~~~bash
docker buildx build --cache-from type=registry,ref=registry.example.com/team/app:buildcache --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max --tag registry.example.com/team/app:1 --push .
~~~

This is **illustrative syntax** and will not run without a real registry, repository, credentials, builder, and push permissions. Never use uncontrolled cache refs in real pipelines.

Common misconception: external cache `--cache-to/--cache-from` primarily reuses **build/layer cache results**. **Do not assume contents inside `RUN --mount=type=cache` are automatically packaged and restored across external layer caches** on every driver, backend, or BuildKit version. If a pipeline must restore a package manager's cache on fresh runners, design and test that caching strategy explicitly while controlling access and avoiding sensitive data.

### 8.2. Ephemeral CI Runners and "Cold" Caches

A common scenario:

~~~text
Developer laptop:
  build #1 -> downloads dependencies, populates cache mount
  build #2 -> when RUN re-executes, leverages cache mount

Single-use CI runner:
  job #1 -> fresh builder, cache mount may be empty
  job #2 -> another builder, cache mount may be empty again
~~~

This does not prove the Dockerfile cache mount is wrong. It shows the builder's lifetime and cache persistence strategy do not match expectations. Measure cache hit rate, package download time, storage cost, and sharing risk before adding complex caching layers to CI.

## 9. Correctness, Security, and Reproducibility

A cache mount should be treated strictly as a **performance booster that can vanish at any time**. A valid build must never depend on a cache file generated by an earlier build with no fallback source.

### 9.1. Do Not Replace Lockfiles and Integrity Checks with Cache

For example, `npm ci` relies on `package-lock.json`; pip/Poetry support version pinning and hashes; Maven/Gradle provide artifact and checksum controls depending on setup. Cache stores previously downloaded files; **it does not prove an artifact is trustworthy**.

Common risks:

- Unpinned dependencies: another build fetches a newer version despite having cache.
- Sharing cache across projects at different trust levels, introducing cache poisoning or wrong-artifact risks.
- Cache from another platform/toolchain applied inappropriately.
- Upstream package repository changes, expires tokens, or becomes unreachable while cache is empty.
- A build step accidentally treats a previous cached file as a **source of truth**, making clean builds non-reproducible.

When high reproducibility is required, pin versions/digests, verify integrity, use trusted package repositories, and periodically test **cold builds**.

### 9.2. Cache Mounts Are Not for Secrets

Do not store tokens, private keys, passwords, or persistent auth files inside a cache mount assuming "it's not in the image so it's safe." Cache mounts can persist across builds, be shared within a builder, and are harder to govern than a secret store.

To pass build-time secrets, use **BuildKit secret mounts** or SSH mounts:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=registry_token,required=true \
    sh -c 'test -r /run/secrets/registry_token'
~~~

This is syntax illustration; the step requires supplying the secret at build time and should not be run without the lab secret. `type=secret` differs from `type=cache`: secrets are supplied to a single step through a dedicated mechanism, not a long-lived cache area. The build script must still avoid writing secret values to layers, caches, logs, or artifacts.

**Protect the builder:** anyone with admin access to the builder/daemon can inspect build data. Do not treat `sharing=private` or `uid/gid` as a complete security boundary between untrusted tenants; segregate builders, permissions, and caches per organizational policy.

### 9.3. Cache Is Not Filesystem Output to Copy into the Image

A common design bug is mounting cache over the exact path where **required application outputs** are written, then forgetting to copy artifacts outside the mount. For instance, mounting a cache at `/app/dist` and expecting `dist` to appear in the final image. Because mount contents are not committed into image layers, artifacts disappear when the step ends.

Design rules:

- Use cache mounts for **regenerable acceleration files**: download caches, module caches, indexes, compiler caches.
- Runtime outputs must be written into the normal filesystem outside any cache mount, then copied to the runtime stage in multi-stage builds.
- For tools that mix cache and outputs in one directory, configure the tool or separate paths before mounting.

## 10. Measuring and Diagnosing Cache Mounts

**You cannot conclude a cache mount is effective simply because the second build is fast.** The second build may have completely hit layer cache. Distinguish the outcomes.

| Observation | Likely explanation | How to check |
| --- | --- | --- |
| `RUN` step displays `CACHED` | BuildKit used layer cache; package manager did not run | Use `--progress=plain`, make a change forcing the step to run |
| `RUN` step runs yet downloads much less | Cache mount likely held matching artifacts | Check package manager logs, network, downloaded byte count |
| Every CI run downloads everything | Fresh builder/cache is not persisted | Check runner and `docker buildx ls` |
| `permission denied` writing to cache | Wrong UID/GID/mode; older cache owned by another user | Check `USER` on `RUN`, `target`, and ownership options |
| APT reports lock held | Another build is concurrently writing APT data | Use `sharing=locked` on the APT cache mounts |
| Using cache yet image remains large | Installed packages/artifacts in filesystem layer are still large, or cache wrote to wrong target | Analyze `docker history`, image size, where tool actually writes |
| No change in build duration | Fast network/local repo, low cache hit, or wrong path | Inspect logs and benchmark the specific step |
| Cache disappears after builder cleanup | GC/prune removed cached data | Valid behavior; build must still be able to regenerate it |
| Cache consumes large disk space | Builder retains multiple generations of dependencies/artifacts | Check disk usage and authorized GC policies |
| Multi-architecture builds yield strange results | Cache holds platform/toolchain-dependent artifacts | Check IDs, toolchains, builder, and per-platform isolation |

### 10.1. Inspection Commands

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker buildx du
docker system df
docker system df -v
~~~

`docker buildx du` reports cache disk usage for the active builder when supported by the version/driver, while `docker system df` summarizes local Docker data such as images, containers, volumes, and build cache per Engine capability. Do not mechanically add these figures into "registry push size": builder cache and image artifacts have distinct lifecycles.

### 10.2. Controlled Cache Cleanup

~~~bash
docker buildx prune
~~~

This command **can delete builder cache** (depending on flags and confirmation), forcing subsequent builds to recompute/re-download. Only run it on builders you manage and whose impact on other pipelines you understand. Never run `docker system prune -a --volumes` to "reset cache mounts" in a shared environment: broad pruning can affect important images, containers, and volumes.

In a suspected package-poisoning incident, pruning alone is insufficient: verify upstream dependency sources, checksums, repository permissions, lockfiles, and build artifacts.

## 11. Misconceptions to Avoid

**"Cache mounts turn cached data into image layers."** No. Data written *into a cache mount* is not committed into the filesystem diff. Packages installed outside the mount still reside in the image and contribute to size.

**"A fast second build proves the mount was reused."** Not necessarily. If `RUN` did not execute, that was layer cache. Force the step to re-run while preserving the builder/cache mount to verify package download reuse.

**"`--no-cache` deletes all caches."** No. It mainly prevents reusing layer cache for the current build; it is not a command that wipes all builder cache mounts, logs, registry artifacts, or secrets.

**"Using the same `id` makes CI runners share data."** Not automatically. `id` selects a cache area within a single builder; independent builders generally do not share cache mount state.

**"`sharing=shared` is always fastest and best."** No. Some tools like APT require locking and should use `sharing=locked`. Parallel execution can trade off speed against data integrity.

**"Cache mounts make builds reproducible."** No. Reproducibility depends on lockfiles, dependency sources, toolchains, platforms, checksums, environment, and build policies. Caches only aid performance.

**"Since cache isn't in the image, storing secrets there is safe."** No. Caches have their own lifecycles and sharing scopes and are not designed as secret stores. Use dedicated secret/SSH mounts.

## 12. Comprehensive Practice Exercises

### Exercise A: Identifying Layer Cache vs. Cache Mounts

1. Create `pip-cache-lab` with the three files from section 4 and run the first build with `docker buildx build --progress=plain --load`.
2. Re-run the build **without changing inputs**, noting which steps report `CACHED`.
3. Build with `--no-cache` on the same builder, observing the pip step re-run and potentially leverage files from the cache mount.
4. Explain why the two cache types accelerate different stages and why you cannot conclude from total build duration alone.

### Exercise B: Fixing a Dockerfile Using npm Cache Incorrectly

Consider this Dockerfile:

~~~dockerfile
FROM node:24-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
RUN rm -rf /root/.npm
CMD ["node", "src/server.js"]
~~~

Propose improvements:

- Add `.dockerignore` to exclude `node_modules`, secrets, and unnecessary cache files.
- Copy `package.json` and `package-lock.json` before installing dependencies.
- Use `RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev`.
- Copy source code after dependency installation; retain only required runtime artifacts.
- Remove `RUN rm -rf /root/.npm` in a later layer once the package download cache lives on a BuildKit cache mount.

### Exercise C: Selecting Sharing and Ownership

1. Explain why the APT pattern uses `sharing=locked` rather than allowing lock-free shared writes.
2. For a `RUN` step executing under `USER 10001:10001`, add `uid=10001,gid=10001` to the cache mount.
3. Describe what happens if an existing cache holds files owned by another UID; explain why changing `uid` on the mount options alone may not fix every file.
4. Compare `shared`, `locked`, and `private` across concurrency, disk usage, and reusability.

### Exercise D: Designing Caching for CI and Security

Suppose a laptop builds quickly while single-use CI runners re-download dependencies on every job. Do the following:

1. Check which builder executes builds with `docker buildx ls`.
2. Distinguish external layer cache `--cache-to/--cache-from` from data inside `RUN --mount=type=cache`.
3. Propose how to measure before/after, bound cache storage cost, verify builder/driver, and avoid assuming cache mounts are auto-exported.
4. Explain why private registry tokens must be supplied via secret mounts rather than written into shared download caches.
5. State how to handle cache eviction: builds must still re-download artifacts and complete accurately from authorized sources.

### Completion Criteria

You meet the lab objectives when you can explain that **layer cache skips steps**, whereas **cache mounts let re-executed steps reuse data**; write Dockerfiles with accurate cache mount paths and permissions, choose appropriate sharing modes, verify behavior via Buildx, and avoid relying on caches for correctness or secret storage. This forms the foundation for optimizing Dockerfile/BuildKit workflows in development and CI/CD while preserving maintainability, reproducibility, and release image safety.

### References

- [Dockerfile reference: RUN --mount=type=cache](https://docs.docker.com/reference/dockerfile/#run---mounttypecache)
- [Docker: Optimize build cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build cache backends](https://docs.docker.com/build/cache/backends/)
- [Docker: Cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker: BuildKit overview](https://docs.docker.com/build/buildkit/)
- [Docker: Buildx CLI reference](https://docs.docker.com/reference/cli/docker/buildx/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
