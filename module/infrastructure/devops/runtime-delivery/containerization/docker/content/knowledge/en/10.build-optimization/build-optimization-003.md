# Instruction Ordering and Layer Reuse Conditions

You edit one line of JavaScript and rerun `docker build`. Docker reinstalls every library via `npm ci`, downloads many packages over the network, and takes nearly as long as the first build. A colleague merely reorders a few lines in the Dockerfile, and the next build finishes much faster. There is no magic here: **the ordering of instructions determines which steps can reuse results from the build cache and which steps must be re-executed**.

In the Docker module, build optimization is not only about shrinking image size; it is also about managing **inputs, dependency relationships, and reusability** across steps. This lesson moves from how Docker/BuildKit determines cache hits to Dockerfile ordering rules, then verifies them with a runnable experiment and applies them to real-world applications.

## Learning Objectives

After this lesson, you will be able to:

- Explain the differences among **image layers**, **build cache**, **cache mounts**, and a container's **writable layer**.
- Interpret cache keys based on instructions, relevant inputs, and preceding build state; predict which steps must rerun when a file or parameter changes.
- Order `COPY`, `RUN`, `ARG`, `ENV`, and dependency-installation steps so that source code changes do not inadvertently invalidate the cache of stable parts.
- Identify reuse conditions for `COPY`/`ADD`, `RUN`, `FROM`, and BuildKit mounts.
- Use `.dockerignore`, cache mounts, and multi-stage builds intentionally.
- Inspect results with `docker build --progress=plain`, `--no-cache`, and Buildx cache options; avoid confusing a cache hit with artifact correctness or security.

## 1. Three Types of Data Often Mistaken for a "Layer"

Before optimizing, separate three concepts:

| Concept | When is it created? | Purpose | Lifecycle |
| --- | --- | --- | --- |
| **Image filesystem layer** | During image creation, when an operation makes filesystem changes | Packages the read-only contents of an image; can be shared across multiple images/containers | Persists according to the image and cleanup policies |
| **Build cache** | Builder stores results of previously executed operations | Avoids rerunning an operation when its relevant inputs are determined to be equivalent | Depends on the builder, cache backend, and prune/GC policies |
| **Writable container layer** | When creating a container from an image | Holds a container's runtime-specific changes without updating the image | Usually lost when the container is removed |

Not every Dockerfile instruction creates a new filesystem layer. For example, `CMD` typically modifies **image metadata** without adding files to the filesystem. With BuildKit, the accurate way to analyze performance is as a **graph of build operations whose results can be cached**, rather than simply counting `RUN` lines or final layers.

When running a container, changes made in its writable layer **are not automatically fed back into the build cache by Docker**. The next build takes its inputs from the Dockerfile, build context, base image, build arguments, and builder state—not from files manually edited via `docker exec` in another container.

```mermaid
flowchart TD
    B["Dockerfile + build context + base image"] --> K["BuildKit / builder"]
    K --> O1["Step 1: FROM"]
    O1 --> O2["Step 2: COPY stable files"]
    O2 --> O3["Step 3: RUN install dependencies"]
    O3 --> O4["Step 4: COPY source code"]
    O4 --> O5["Step 5: RUN build application"]
    O5 --> I["Resulting image"]
    K <--> C["Build cache: per-operation results"]
    I --> R["docker run"]
    R --> W["Container-specific writable layer"]
```

**Optimization goal:** keep **expensive and infrequently changing** operations in positions with stable inputs, and place **cheap or frequently changing** operations near the end of the dependency chain.

## 2. How Does Docker Decide Cache Hits and Cache Misses?

Broadly speaking, a step can reuse the cache if the builder finds a stored result matching **all relevant inputs** for that step.

These inputs may include:

1. **Operation definition:** for example, the `RUN` command, `COPY` destination path, environment variables passed to the operation, user permissions, and meaningful options.
2. **Input state from preceding steps:** a step builds atop the filesystem/config produced by earlier steps. When inherited state changes, the dependent step's result may no longer match.
3. **Files involved in the build:** `COPY`/`ADD` depend on the contents and relevant metadata of selected files; `RUN --mount=type=bind` also has file inputs to evaluate.
4. **Base image and platform:** changing the base image/digest, target OS/CPU, or an upstream dependency can alter the entire dependent chain of results.
5. **Available cache state and scope:** the same Dockerfile may hit the cache on a laptop yet miss on a fresh CI runner if no cache has been supplied to that builder.

A conceptual way to picture this:

```text
cache key of step N
    = function of (operation N,
                   required inputs,
                   parent build state / connected inputs)
```

This is a **conceptual model**, not a fixed byte-level formula across every BuildKit version. BuildKit can organize a build as a dependency graph, reusing independent results rather than treating the entire Dockerfile as a simple linear sequence. Still, **if an operation depends on a changed result, the builder typically needs to recompute that result**.

### A Cache Hit Does Not Mean the Whole Outside World Was Rechecked

Docker/BuildKit **does not automatically rerun a `RUN` command to check whether external data has changed**.

Example:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
```

If the `RUN` operation and input state still match the cache, the builder can reuse the old result even if the remote package repository has published an update. A cached build is not a promise to fetch the newest package.

Similarly:

```dockerfile
RUN curl -fsSL https://example.org/build-data.json -o /data.json
```

If you fetch a resource that changes over time from a URL, new content on the server does not automatically invalidate the `RUN` command's cache. To ensure the right version, **pin and verify inputs**; when a controlled refresh is required, use a policy-driven rebuild process (and `--no-cache` or a cache-busting input when truly needed) rather than relying on an unversioned URL.

## 3. Two Dockerfiles: Same Outcome, Different Cacheability

Consider a Node.js application with `package.json`, `package-lock.json`, and source code.

### 3.1. Inefficient Ordering

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY . .
RUN npm ci --omit=dev

CMD ["node", "src/server.js"]
```

`COPY . .` brings nearly the entire build context into the image before running `npm ci`. Changing only `src/server.js` alters the input to `COPY`. Because the upstream result that `RUN npm ci` relies on changed, the dependency-installation step easily misses the cache and reruns even though the lockfile did not change.

### 3.2. Better Ordering

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Here the builder sees two distinct input groups:

- `package.json` and `package-lock.json`: define the dependency graph and generally change less often than application code.
- `src/`: application content that changes frequently.

When only `src/server.js` changes, `COPY package*.json` and `RUN npm ci` can reuse the cache. The builder only needs to process from the changed source-copy step and its dependents onward.

When `package-lock.json` changes, copying manifests and installing dependencies must be re-evaluated; downstream steps using those results may also need to rerun.

### Change Propagation Diagram

```mermaid
flowchart TD
    L["package.json + package-lock.json"] --> D["COPY manifests"]
    D --> N["RUN npm ci"]
    N --> S["COPY src/"]
    A["src/"] --> S
    S --> T["RUN test/build if any"]
    T --> I["Image"]
    C1["Edit src/"] -.->|"Affects from COPY src/ onward"| S
    C2["Edit lockfile"] -.->|"Affects dependency chain"| D
```

**Do not merely memorize "put `COPY` lower down."** Separate **groups of inputs with different rates of change**, and place each group right before the step that actually needs it. If `npm ci` requires additional config files or workspace manifests, copy those files before `RUN` as well so the cache stays accurate.

## 4. Self-Contained Lab: Observing Cache Hits and Cache Misses

This lab requires neither Node.js on the host nor any package registry beyond pulling the Alpine base image the first time. Docker Engine/BuildKit or Docker Desktop must be ready.

Create a working directory `cache-lab` with three files:

```text
cache-lab/
├── Dockerfile
├── deps.txt
└── src/
    └── message.txt
```

**File `deps.txt`:**

```text
dependency-set=v1
```

**File `src/message.txt`:**

```text
hello from source v1
```

**File `Dockerfile`:**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

WORKDIR /app

# Simulate a relatively stable dependency set.
COPY deps.txt ./deps.txt
RUN cp deps.txt dependency-snapshot.txt

# Source code that changes more frequently.
COPY src/ ./src/
RUN cp src/message.txt message.txt

CMD ["sh", "-c", "cat dependency-snapshot.txt; cat message.txt"]
```

The line `RUN cp deps.txt ...` only **simulates** an expensive dependency step like `npm ci` without actually installing packages. That way, the experiment is unaffected by external registry speeds beyond Docker Hub. The goal is to observe cache ordering, not to benchmark library installation time.

### 4.1. First Build

Open a terminal inside `cache-lab` and run:

```bash
docker build --progress=plain -t cache-lab:first .
docker run --rm cache-lab:first
```

Expected container output:

```text
dependency-set=v1
hello from source v1
```

On the first build with an unpopulated builder cache, the steps must execute. In the `--progress=plain` output, watch the `COPY` and `RUN` operations.

### 4.2. No Files Changed: Rebuild

```bash
docker build --progress=plain -t cache-lab:repeat .
```

With the same builder, base image, and unchanged inputs, you will typically see many steps marked **`CACHED`**. If the cache was cleared, the builder changed, or the base image updated, you may not observe the exact same output.

`CACHED` means the builder reused **the result of the corresponding build step**—not that Docker re-ran the command and detected no difference.

### 4.3. Change Only the Source Code

Edit `src/message.txt` to:

```text
hello from source v2
```

Then run:

```bash
docker build --progress=plain -t cache-lab:source-v2 .
docker run --rm cache-lab:source-v2
```

Expected observations:

- `COPY deps.txt` and `RUN cp deps.txt ...` continue to hit the cache.
- `COPY src/` must process the new contents.
- `RUN cp src/message.txt ...` must produce a new result.

Run the container to verify the dependency snapshot remains `v1` while the message becomes `v2`.

### 4.4. Change the Dependency Input

Edit `deps.txt` to:

```text
dependency-set=v2
```

Then run:

```bash
docker build --progress=plain -t cache-lab:deps-v2 .
docker run --rm cache-lab:deps-v2
```

Because `COPY deps.txt` has new content, that step and the `RUN` immediately following it no longer match the old cache. Subsequent steps building on that changed state may also need to be reprocessed even though `src/message.txt` did not change.

### 4.5. Test Touching Timestamps Without Changing Content

On systems with `touch` (e.g., Linux/WSL), you can run:

```bash
touch src/message.txt
docker build --progress=plain -t cache-lab:touch .
```

For file checksums used by `COPY`/`ADD`, Docker/BuildKit inspects contents and relevant metadata, but **file modification time (`mtime`) is not used as a cache-invalidation factor** under Docker's caching rules. If only `mtime` changes while file content and permissions stay identical, you will typically continue to see a cache hit.

Do not conclude that **all** metadata is ignored: file permissions, paths, and other attributes can be inputs to matching, depending on the operation and builder.

### 4.6. Compare Sizes and Results

```bash
docker image ls cache-lab
docker image history cache-lab:deps-v2
docker image inspect cache-lab:deps-v2 \
  --format '{{.Id}}'
```

Images across multiple builds can share layers; the total size shown in image listings does not mean physical disk usage grows linearly with every tag.

Once verified, remove only the lab images no longer used by containers if you want to reclaim space. Never run global prune commands on a machine holding caches/images for other projects.

## 5. Cache Conditions per Dockerfile Instruction

| Instruction / operation | Primary reuse condition | Notable changes that matter |
| --- | --- | --- |
| `FROM` | Base image/variant and resolved content reference | Different base image/digest or target platform |
| `WORKDIR`, `USER`, and effective metadata | Operation definition plus preceding state | Changing directory, user, or options affecting later steps |
| `COPY` / `ADD` from build context | Selected source set, relevant content/metadata, and destination state | Changing file content, path, mode; new files matching source pattern |
| Standard `RUN` | Command definition and relevant environment/inputs from prior steps | Changing command, active ARG/ENV, or upstream filesystem |
| `RUN --mount=type=bind` (BuildKit) | Mount definition and relevant metadata/content of source files | Changing bind-mounted files or mount options |
| `RUN --mount=type=cache` (BuildKit) | Operation cache key and ordinary inputs | **Cache mount** contents are acceleration data, not versioned inputs guaranteed to auto-invalidate |
| `ARG` | Scope and value used in dependent operations | Changing a consumed ARG value can cause a cache miss |
| `ENV` | Image build metadata/environment values | Changing ENV can affect subsequent commands/steps |
| `CMD`, `ENTRYPOINT` | Image runtime metadata | Changing configuration can change image ID without always creating a filesystem layer |

Point to remember: **steps are only affected when a change lies along their relevant dependency path**. BuildKit tracks an operation graph, so "every line below always reruns" is a simplified mental model for linear Dockerfiles rather than a strict rule for every build graph.

### `RUN` and External Data Changes

`RUN apt-get update`, `RUN npm install`, or `RUN curl URL` can depend on the Internet. The builder **does not automatically track whether a website, repository, or package registry changed contents between builds** simply because it previously cached the `RUN` command's result.

This has two consequences:

- A cache hit can be **fast yet stale** relative to external sources.
- A cache miss can produce a **different** result even when the Dockerfile did not change, if external dependencies are not pinned.

To increase predictability, use lockfiles, version pinning, appropriate base image digests, governed registries/mirrors, checksums, and controlled dependency-update workflows. **Caching is a performance mechanism, not proof of reproducibility or supply-chain security.**

## 6. `.dockerignore`: Avoid Sending Unrelated Files

A Docker build has a **build context**. In:

```bash
docker build -t myapp:dev .
```

the `.` is the context directory. Non-excluded files can be included in context transfers or become inputs to `COPY`. If you write `COPY . .`, log files, pre-existing dependency folders, editor caches, or unneeded data can inadvertently enter the image and cause the copy step to change more frequently.

Example `.dockerignore` for a Node.js project:

```dockerignore
.git
node_modules
dist
coverage
*.log
.env
.env.*
*.tar
```

Effects:

1. Reduces unnecessary data in the build context.
2. Prevents sensitive files or temporary data from entering the image via `COPY . .`.
3. Reduces pointless changes that invalidate the cache of a broad `COPY` step.
4. Clarifies which inputs are genuinely required for the build.

**Caution:** `.dockerignore` is not the only defense against secret exposure. If the build truly requires a specific file, decide whether to use a BuildKit secret mount instead of copying it. If you exclude a needed file, `COPY` may fail or the image may lack required content.

Ignore patterns follow Docker's own matching rules; projects with multiple Dockerfiles may also have Dockerfile-specific ignore files. Do not assume the rules are always identical to `.gitignore`.

### Why Is `COPY package*.json` Usually Better Than `COPY . .`?

With `COPY package.json package-lock.json ./`, only those manifest files are direct inputs to the copy step. Editing `README.md` or `src/server.js` does not change the checksum of that manifest set.

Conversely, placing `COPY . .` before dependency installation turns many unrelated files into inputs for that copy step, increasing cache misses and propagating them to the package installation command.

## 7. BuildKit Cache Mounts: Retaining Downloaded Data Across RUN Executions

Layer caching **skips the entire operation** on a cache hit. But on a cache miss, a step like `npm ci` still has to rerun. In that case, BuildKit supports **cache mounts** to retain reusable data **inside the re-executed operation itself**.

Node.js example:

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

In this example:

- `package-lock.json` remains the basis for `npm ci` to install the locked dependency graph.
- When no inputs change, the **`RUN` step/layer cache** can be reused and `npm ci` does not run.
- When the lockfile changes and forces `RUN` to rerun, the **cache mount** at `/root/.npm` can retain downloaded npm packages to reduce network traffic.
- Cache mount contents **are not automatically packaged into the final image filesystem layer**. Dependencies installed into `node_modules` by `npm ci` remain part of the ordinary build step output.

By nature, a cache mount is **acceleration data that can be evicted and is not guaranteed to persist forever**. Builds must still succeed when the cache mount is empty. Never make a cache mount the sole source of a deliverable artifact.

### Cache Mounts Differ from Container Named Volumes

`RUN --mount=type=cache` is a **BuildKit build-time** mechanism, not `docker volume create` or Compose `volumes` for runtime application persistence. A container started from the image does not automatically mount the cache mount used by a previous `RUN` command.

Beyond `type=cache`, BuildKit supports other mount types such as `bind` (for using inputs without committing them to layers) and `secret` (for supplying temporary confidential data). Never use a cache mount to store secrets.

### Avoid Changing Inputs Prematurely

In a real project, `npm ci` can reuse its layer cache only when the lockfile, package manifest, and related inputs stay unchanged. If your install command depends on additional config or workspace files, copy those files **before** the dependency installation step. "Optimizing" by omitting genuinely required files can produce broken builds or builds that only work on a laptop.

## 8. Multi-Stage Builds and Cache Scope

A multi-stage Dockerfile separates:

- **Build stage:** compilers, build tools, test dependencies, intermediate artifacts.
- **Runtime stage:** only the components needed to run the application.

Example of a simple Node.js app with production dependencies:

```dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY --from=deps /app/node_modules ./node_modules
COPY --chown=node:node package.json ./
COPY --chown=node:node src/ ./src/

USER node
CMD ["node", "src/server.js"]
```

Goals of this example:

1. When only files in `src/` change, the `deps` stage can keep its cache while the runtime stage copies only the updated source.
2. When the lockfile changes, the dependencies stage rebuilds and the runtime stage receives the updated `node_modules`.
3. The cache mount speeds up `npm ci` when it has to run, without carrying the npm cache into the runtime image.
4. Keeping only production dependencies in the runtime stage reduces unnecessary components compared to shipping the entire build toolchain in the final image.

**Limitation:** if the application needs TypeScript transpilation, asset bundling, native module compilation, or other build steps, you must design an additional builder stage and copy the resulting artifacts. Do not blindly apply `npm ci --omit=dev` to projects that need `devDependencies` to compile. In monorepos, workspace package manifests or configuration files required for dependency resolution must also be included at the right step.

### Stage Caching Is Not Infinite Memory

A build can use caches from earlier stages or CI cache exports. However, when the builder changes, caches are pruned, or platform flags differ, cache hits will differ. Declaring multiple stages **does not automatically guarantee** faster builds: stage boundaries must serve the goals of minimizing inputs, isolating dependencies, and shrinking the runtime image.

## 9. How `ARG`, `ENV`, and `FROM` Affect Invalidation

Build arguments can trigger cache misses when used by relevant operations. Example:

```dockerfile
# syntax=docker/dockerfile:1
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine

ARG BUILD_MODE=development
RUN echo "mode=$BUILD_MODE" > /build-mode.txt
```

Changing `NODE_VERSION` changes the base image and can affect the entire build. Changing `BUILD_MODE` affects the step writing `/build-mode.txt` and any dependent operations.

`ENV` is also part of the image configuration and the environment for subsequent steps. Setting a frequently changing `ENV` too early can unnecessarily invalidate the cache of downstream steps that depend on it.

### Where Should ARG Be Placed?

- Declare an `ARG` used in `FROM` **before `FROM`** when selecting the base image.
- Declare/consume `ARG` inside a stage **close to the steps that actually need it** when Dockerfile structure allows, avoiding placing volatile inputs ahead of expensive unrelated steps.
- In multi-stage builds, understand that `ARG` is stage-scoped; a stage derived from a parent stage may inherit previously declared/consumed `ARG`s, while independent stages need appropriate declarations.
- Do not put `ARG CACHEBUST=<timestamp>` at the top of a Dockerfile on every build just to guarantee "freshness": doing so needlessly breaks most of the cache.

**Security:** `ARG` and `ENV` are not places to store secrets. Values can appear in history, image config, build provenance, or logs. Use BuildKit's temporary secret mechanism when a build needs credentials, and manage runtime secrets through the deployment platform.

## 10. When a Cache Hit Is Not What You Want

During maintenance and troubleshooting, you sometimes need to regenerate results instead of reusing the cache.

### 10.1. Rebuild Without Instruction Cache

```bash
docker build --no-cache --progress=plain -t myapp:rebuild .
```

`--no-cache` instructs the builder not to reuse normal build cache results for steps. However, **it does not automatically pull the latest base image**.

If you want to check for and update the base image by tag when appropriate:

```bash
docker build --pull --no-cache --progress=plain -t myapp:fresh .
```

`--pull` asks the builder to check/fetch a newer base image if available; actual behavior depends on the registry, permissions, and tag. In production environments, proactively update base digests and evaluate changes rather than hoping mutable tags guarantee reproducibility.

### 10.2. Inputs That Do Not Automatically Invalidate the Cache

| Situation | Why can the builder still reuse old cache? | Proper solution |
| --- | --- | --- |
| A URL fetched in `RUN curl ...` changes content | Cache does not track external endpoint modification times | Use pinned URLs/versions/checksums and a controlled update process |
| A package repository publishes a new release | The `RUN` command and upstream inputs did not change | Pin versions, use lockfiles, and follow a scheduled update/rebuild process |
| A secret supplied to `RUN --mount=type=secret` changes | **Secret contents do not automatically participate in the cache key** | Do not tie correctness to secrets; when needed, control invalidation via a non-sensitive input |
| Only a file's `mtime` changes | `mtime` does not alter the `COPY`/`ADD` cache checksum | Treat meaningful content/metadata changes as inputs; do not rely on `touch` to bust cache |
| CI runs on a fresh builder | No cache exists to match, even if Dockerfile and files are unchanged | Import cache from an authorized source, or accept cold builds |

With BuildKit secret mounts, attributes like the mount ID or target path can contribute to the operation definition, but **secret contents** should not be mistaken for an input that automatically invalidates the cache. If you must bust the cache when a secret rotates, change a non-sensitive `ARG` representing the credential version; never write the secret itself into an `ARG`.

### 10.3. Clearing Cache Differs from Fixing the Dockerfile

Commands like `docker builder prune` or `docker buildx prune` remove build results no longer marked to keep. That reclaims disk space, but makes subsequent builds slower until the cache warms back up.

Do not run `docker system prune -a`, `docker buildx prune -a`, or global cleanup commands on shared or critical CI machines without confirming exactly what data will be deleted and who uses it. **Diagnose with `--progress=plain` first; cache pruning is a resource-management decision, not a mandatory fix for every build issue.**

## 11. Caching in CI and Buildx: Moving Cache Between Builders

A laptop running repeatedly on the same builder retains local cache. In CI, each job may run on a fresh runner, leaving the builder without prior cache. Buildx supports cache import/export across multiple backends, depending on the builder driver and configuration.

Conceptual example using an organizational **registry cache**:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:1.0.0 \
  --push .
```

Prerequisites before running:

- The registry and repository exist, and the CI account has appropriate push/pull permissions.
- The selected builder supports the chosen cache exporter/importer; capabilities depend on the driver and image store mode.
- The pipeline controls cache write permissions and cache sources so untrusted sources cannot tamper with builds.
- Retention, size, and access controls for cache artifacts are managed; never put secrets into layers or caches that may be published.

`mode=max` can export more intermediate cache results than `mode=min`, improving reuse in multi-stage builds, though it can also increase cache size and transfer times. Do not assume remote caching is always faster: for small artifacts over slow networks, cache-transfer overhead may outweigh the savings.

### Measure Time Instead of Guessing

An evaluation workflow should compare:

1. **Cold build:** builder with no project cache (in a controlled test environment).
2. **Warm build:** identical inputs, same builder, cache present.
3. **Source change:** changing only one source file.
4. **Dependency change:** changing the lockfile or manifest.
5. **CI build:** importing/exporting cache over the network if the pipeline actually uses it.

Record total duration, `CACHED` steps, transferred data, and image size. Never draw absolute conclusions from a single build's timing difference, because network, CPU, CI runner load, and package registries fluctuate.

## 12. Optimal Caching Does Not Mean a Small Image or a Correct Build

Three related goals are not identical:

| Goal | What is needed? | Is build caching alone enough? |
| --- | --- | --- |
| **Fast builds** | Keep inputs stable, order steps properly, use cache mounts and remote cache when beneficial | Caching is an important tool |
| **Small images** | Use multi-stage builds, choose suitable runtimes, exclude unneeded artifacts, avoid leftover temporary files in layers | **No** |
| **Verifiable / reproducible results** | Pin base images and dependencies, verify checksums/provenance, run tests, manage SBOM/provenance | **No** |

What NOT to do:

```dockerfile
FROM alpine:3.21
RUN wget -O /tmp/big.tar.gz https://example.org/big.tar.gz
RUN rm -f /tmp/big.tar.gz
```

Files created in an earlier layer can still consume image size even when deleted in a later layer. If you must download and process temporary data, combine creation and cleanup within the same `RUN`, use multi-stage builds, or use appropriate BuildKit mounts.

However, **combining every `RUN` into one giant line is not an absolute optimization rule**. An overly large `RUN` command causes a small edit to invalidate the cache for far too much work. Balance cacheability, clarity, layer behavior, and image size rather than simply counting layers.

### Supply-Chain Security

A cache hit speeds up builds yet can still reuse results containing outdated dependencies. Security updates require their own schedule and policy: updating base image digests, pinning and refreshing dependencies, running vulnerability scans, and testing before release.

Distinguish **cached results** from **trusted results**. Caches should come from builders/registries with controlled permissions; seeing a successful build or `CACHED` does not prove an image is free of vulnerabilities or tampering.

## 13. Workflow for Diagnosing Slow Builds

When "editing one line rebuilds the whole project," check in this order:

```mermaid
flowchart TD
    A["Unusually slow build"] --> B["docker build --progress=plain"]
    B --> C{"Do expensive steps show CACHED?"}
    C -->|"Yes"| D["Measure other steps: copying source, compiling, exporting, pushing"]
    C -->|"No"| E["Find the first step that misses the cache"]
    E --> F{"Is COPY . . before dependency install?"}
    F -->|"Yes"| G["Separate manifests/lockfile first, source afterward"]
    F -->|"No"| H["Check base, ARG/ENV, input files, builder/cache source"]
    G --> I["Test source-only and lockfile-only changes"]
    H --> I
    I --> J["Compare results and durations"]
```

**Investigation checklist:**

| Question | Command / check | What to conclude |
| --- | --- | --- |
| Is the builder using BuildKit and displaying clear steps? | `docker build --progress=plain ...` | Which steps hit/miss the cache and take time |
| Is the build context too large? | Observe build output and `.dockerignore` | Which files do not need to be sent or copied |
| Are manifests copied separately? | Read `COPY`/`RUN` ordering | Do source changes trigger dependency reinstalls? |
| Are there unexpected inputs? | Inspect files in `COPY` scope, lockfiles, build configs | Which inputs are changing unnecessarily |
| Did base/platform/ARG change? | Compare Dockerfile, CLI build flags, and pipeline | Is the cache key changing from early steps? |
| Does cache exist on that builder? | `docker buildx ls`, CI cache config | Is it a cold builder or missing cache import? |
| Are package downloads rerunning because lockfile changed? | `--progress=plain`, cache mount, package manager logs | Layer cache missed, but is the cache mount helping? |
| Build succeeded, yet image is too large? | `docker image history`, `docker image ls` | Optimize layers/artifacts separately from build speed |

When you get cache misses, do not randomly add `--no-cache`. That flag explicitly **disables reuse** and usually makes builds slower. Use it to verify correctness or force an intentional refresh, not to speed things up.

## 14. Common Misconceptions

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "Docker cache depends only on Dockerfile content." | **False** | Build context files, upstream state, base/platform, and other inputs also matter |
| "Changing one file in `src/` always forces reinstalling dependencies." | **False** | Copying manifests earlier lets dependency installation retain its cache |
| "If `RUN npm ci` shows `CACHED`, npm just checked the registry and saw no changes." | **False** | The command may not have run at all |
| "Changing the content of a `COPY`ed file changes the cache key." | **Usually true** | Relevant input files are accounted for in the step's checksum |
| "Changing only mtime with `touch` reliably busts the cache." | **False** | Under Docker's rules, `mtime` is not part of the `COPY`/`ADD` cache checksum |
| "Every Dockerfile instruction creates exactly one filesystem layer." | **False** | Some instructions update metadata without creating a filesystem layer |
| "An npm cache mount is equivalent to a runtime volume." | **False** | Cache mounts are for build time and are not automatically mounted when a container runs |
| "`--no-cache` always pulls the latest base image." | **False** | You also need `--pull` and an image update policy |
| "`COPY . .` before `RUN npm ci` is optimal because it takes fewer lines." | **False** | Unrelated file changes invalidate the dependency-installation cache |
| "A fast-building image is automatically small and secure." | **False** | Those are independent goals that require separate verification |
| "Changing secret mount contents automatically invalidates the RUN cache." | **False** | Secret contents do not automatically become part of the cache key |
| "Combining every RUN command is always better than splitting steps." | **False** | You must balance cache granularity, layer size, and maintainability |

## 15. Questions and Exercises

**Exercise 1 – Predict the cache.** Given the Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
RUN node ./src/build.js
```

If only `src/build.js` changes, which steps can likely use the cache? What if `package-lock.json` changes? Explain using dependency relationships.

**Exercise 2 – Fix an unoptimized Dockerfile.** A project has:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Rewrite the instruction order so source edits do not reinstall dependencies when manifests/lockfiles are unchanged, and state which directories `.dockerignore` should exclude.

**Exercise 3 – Cache hit yet stale dependencies.** A Dockerfile contains `RUN apk add --no-cache curl`; the package registry released a patch, yet the builder continues to report `CACHED`. How would you design an update workflow to avoid blind reliance on caching while still verifying versions?

**Exercise 4 – Cache mount.** `npm ci` must rerun because the lockfile changed. Why can `RUN --mount=type=cache,target=/root/.npm npm ci` be faster than `RUN npm ci`? Is the cache mount included in the final image?

**Exercise 5 – Fresh CI runners.** The Dockerfile is unchanged, yet every CI job spawns a new builder and never sees `CACHED`. Name two approaches: adjusting builder infrastructure or using external cache. Which security aspects must be controlled?

**Exercise 6 – Secrets.** BuildKit uses `RUN --mount=type=secret,id=token ...`. After the token rotates, the `RUN` step still hits the cache. Is that a bug in caching behavior? Should you use `ARG TOKEN=...` to force invalidation?

### Suggested Answers

1. **Exercise 1:** Changing `src/build.js` normally allows `COPY package...` and `npm ci` to hit the cache; `COPY src` and the dependent build step must be re-evaluated. Changing the lockfile alters the dependency branch and can affect downstream steps.
2. **Exercise 2:** Copy `package.json` and the lockfile first, run `npm ci`, then copy source/build inputs and run `npm run build`. Exclude `node_modules`, `.git`, temporary build artifacts, logs, and sensitive files; keep any configs actually needed by the build.
3. **Exercise 3:** Pin base/dependency versions, perform intentional scheduled updates, use `--pull`/`--no-cache` during refresh steps when appropriate, and verify versions and test outcomes rather than expecting "remote updates to automatically wake up the cache."
4. **Exercise 4:** The cache mount retains downloaded data to reuse when `npm ci` must execute; it is not packaged into the final image. Builds must still succeed when the cache is empty.
5. **Exercise 5:** Use persistent builders with suitable GC/retention, or Buildx `--cache-to`/`--cache-from`. Control cache sources, registry permissions, secrets, and CI runner privileges.
6. **Exercise 6:** That is by design; secret contents do not automatically cause a cache miss. Never put real tokens in `ARG`. If active invalidation is required, use a non-sensitive version variable or restructure the build step around trusted inputs.

## Conclusion

**Dockerfile ordering is the build's dependency ordering.** Infrequently changing files/values should precede the expensive steps they genuinely govern; frequently changing files should be copied and processed afterward so unrelated edits do not invalidate the cache. `COPY`, `RUN`, `ARG`, `ENV`, and `FROM` can all affect caching depending on their inputs and context.

BuildKit also provides cache mounts, multi-stage builds, and CI cache sharing, yet no caching mechanism replaces lockfiles, image provenance verification, testing, and security update policies. When optimizing, measure with `--progress=plain`, test source-only and dependency-only changes separately, and weigh **build duration, image size, correctness, and security** before finalizing a Dockerfile for operations.
