# Balancing Layer Count, Clarity, and Cache Efficiency

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **Dockerfile instructions**, **filesystem layers**, **image layers**, **BuildKit cache records**, and **build contexts**; avoid equating "fewest Dockerfile lines" with "best image."
- Explain why the placement of `COPY` and `RUN` affects cache reuse when source code, lockfiles, or base images change.
- Decide when to **combine commands** to avoid leaving intermediate data in layers, and when to **split commands** to improve clarity, diagnostics, and cache hits.
- Use `.dockerignore`, multi-stage builds, and `RUN --mount=type=cache` purposefully to reduce build cost and runtime image size.
- Read BuildKit logs, `docker image history`, and storage stats to measure real differences instead of merely counting layers.
- Identify risks around CI caching, base images, dependencies, sensitive data, and build reproducibility.

## 1. Build Optimization Is Not Simply "Fewest Layers"

Consider a web application team. Their Dockerfile produces a working image, yet every small UI edit forces the pipeline to reinstall all dependencies. The team tries stuffing every command into one long `RUN` to "reduce layers"; the image ends up with fewer layers, yet builds remain slow, logs become unreadable, and errors are hard to isolate.

Conversely, turning every tiny action into a separate `RUN` can leave earlier steps' temporary data inside layers, swelling image size even if later steps delete those files. Neither extreme is optimal.

In Docker, you must balance **at least four goals**:

| Goal | Practical question | Common mistake |
| --- | --- | --- |
| **Final image size** | How much data must the runtime image transfer and store? | Counting layers only; deleting files in a later layer assuming old bytes vanished. |
| **Build speed** | Does a tiny edit force expensive steps to rerun? | Running `COPY . .` too early or merging everything into one uncacheable block. |
| **Clarity and maintainability** | Can teammates tell which step installs dependencies, builds, and cleans up? | Overly long `RUN` blocks mixing unrelated work; hard-to-trace failures. |
| **Reproducibility and security** | Does one commit/lockfile yield predictable artifacts without leaking secrets? | Using floating tags, unverified URL downloads, copying secrets into images/caches. |

There is no magic threshold like "an optimized Dockerfile must have at most five layers." The right balance depends on the application, change frequency, registry network, builder setup, and operational goals.

## 2. Understanding Three Core Concepts: Instruction, Layer, and Cache

### 2.1. An Instruction Is a Directive in a Dockerfile

Example:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY hello.txt ./hello.txt
RUN tr '[:lower:]' '[:upper:]' < hello.txt > upper.txt
CMD ["cat", "/app/upper.txt"]
~~~

Each line such as `FROM`, `WORKDIR`, `COPY`, `RUN`, or `CMD` is an **instruction**. Not every instruction adds filesystem content:

- `COPY` and `ADD` typically introduce filesystem changes.
- `RUN` executes commands in the build environment and may create or alter files.
- `ENV`, `CMD`, `ENTRYPOINT`, `EXPOSE`, and `LABEL` primarily update metadata/config.
- `WORKDIR` sets the working directory and can create the directory if it does not yet exist.

Therefore, **instruction count does not equal filesystem layer count**. Entries in `docker image history` also include config-only metadata entries without filesystem layers.

### 2.2. Filesystem Layers Record Changes

OCI/Docker images stack read-only filesystem layers that merge into the final filesystem view. A layer can hold added files, modified files, or deletion/hiding markers (*whiteouts*) for earlier layers.

~~~mermaid
flowchart TB
    A["Base image layers<br/>Alpine / libraries"] --> B["Layer: COPY manifests"]
    B --> C["Layer: RUN install dependencies"]
    C --> D["Layer: COPY source"]
    D --> E["Layer: RUN compile"]
    E --> F["Runtime image<br/>merged filesystem + config"]
~~~

This diagram is a conceptual model of a simple build, not a claim that every Dockerfile or backend always emits exactly five layers. BuildKit maintains an internal graph and applies optimizations; cache records also do not always map one-to-one to final distributed layers.

**Crucial consequence:** If layer A holds a large file and layer B deletes it, the merged filesystem hides the file, yet layer A's bytes can still persist in the image. Avoid writing intermediate artifacts or secrets into an early layer rather than counting on deleting them later.

### 2.3. BuildKit Cache Stores Reusable Computation Results

BuildKit parses a Dockerfile into an operation graph and caches eligible results so steps with equivalent inputs need not rerun. Relevant inputs can include the instruction, build environment settings, input snapshots, context file contents, and other parameters.

~~~mermaid
flowchart LR
    A["Base image"] --> B["COPY package manifest"]
    B --> C["RUN install"]
    C --> D["COPY source code"]
    D --> E["RUN build"]
    E --> F["Final image"]
    G["Edit source code"] -. "Usually affects only<br/>nodes after COPY source" .-> D
    H["Edit lockfile"] -. "Alters dependency branch<br/>and downstream steps" .-> B
~~~

A cache hit saves time spent installing packages, compiling, or fetching data, even when the final layer count stays unchanged. **Layer count** and **cache efficiency** are related yet distinct questions.

## 3. Cache Invalidation: What Forces a Step to Rerun?

In the standard model:

1. The builder evaluates the base image and instructions along their dependency relationships.
2. For `COPY`, source file contents and relevant metadata feed into the step's checksum.
3. For an ordinary `RUN`, the builder can reuse the prior result if the instruction and relevant inputs are unchanged.
4. When a step produces a new result, **downstream steps depending on that result** can lose cache reuse.

Never assume caching works as "Docker inspects the command string and always reruns if it uses the network." For example:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

When rebuilding with equivalent cached inputs, `RUN apk add` can come straight from cache **without contacting the package repository**, even if upstream published updates. Updating dependencies requires an intentional process (pinning versions, updating base images/lockfiles, appropriate cache policies).

### Cases Where You Should Not Over-Infer

- **File modification time (`mtime`)** alone is typically excluded from `ADD`/`COPY` cache checksums; touching timestamps does not necessarily force a rebuild.
- A `RUN` step without tracked external data sources can still hit cache even when remote registries or package servers change.
- Cache keys can depend on platform, consumed `ARG`/`ENV` values, parent stage snapshots, and mount options.
- Caches can be pruned or missing on fresh CI runners even though the Dockerfile stayed identical.
- Differences between cached builds and clean builds often signal non-reproducibility; inspect sources and dependencies.

**Principle:** Use caching for speed, but **use lockfiles, digests, and source governance** for reproducibility. Caching is not a system for ensuring the newest or safest dependencies.

## 4. `COPY`/`RUN` Ordering: Place Infrequently Changing Inputs First

Consider a Node.js project:

~~~text
service/
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── .dockerignore
~~~

### 4.1. Inefficient Layout When Source Changes Frequently

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

Editing only `src/server.js` changes the input to `COPY . .`. Because `RUN npm ci` builds on that snapshot, it can rerun even though `package-lock.json` did not change. This is especially costly with large dependency trees or slow registries.

### 4.2. Generally More Efficient Layout

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

When only source changes:

- Copying manifests and installing dependencies can **hit the cache**.
- Copying source and steps depending on source receive the updated files.

When the lockfile changes:

- Dependency installation must recompute.
- Downstream dependent steps may also recompute because their base snapshot changed.

This is an illustrative example requiring a `package-lock.json` compatible with the npm version and assuming the app runs using only the copied files. For monorepos, workspaces, or other package managers, files copied before installation must include **every manifest, lockfile, and workspace config affecting dependencies**—never mechanically copy just two files.

### 4.3. Do Not Split `COPY` Into One Instruction per File Excessively

The rule is not "one `COPY` per file." When two files always change together or belong to the same dependency set, grouping them in one instruction keeps things readable:

~~~dockerfile
COPY package.json package-lock.json ./
~~~

Meanwhile, frequently changing files belong **after** expensive dependency installation steps. The goal is choosing **useful cache boundaries**, not maximizing `COPY` instructions.

## 5. When Should Multiple Operations Be Combined into One `RUN`?

Combining commands makes sense when operations are **tightly coupled**, must clean intermediate files within the same filesystem snapshot, or rely on a synchronized package index state.

### 5.1. Debian/Ubuntu Example: Updating Package Index and Installing Together

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Reasons:

- `apt-get update` fetches the package index needed by `apt-get install`.
- Placing both **in the same `RUN`** avoids reusing a stale index layer while a subsequent install expects current package metadata.
- Deleting `/var/lib/apt/lists/*` in the **same `RUN`** prevents committing downloaded lists into the image layer.
- `--no-install-recommends` trims pulled-in packages when unnecessary.

Do not split these into three separate `RUN` instructions merely to make each line look shorter:

~~~dockerfile
# Inefficient pattern in many situations
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
~~~

In the split version, index data can persist in the earlier layer despite being deleted later, and stale-index cache reuse risks increase.

**Note:** APT cache mounts, user permissions, package systems, and base images affect how package indexes are handled. The snippet above is a baseline pattern and does not guarantee an image stays patched or fits every distro.

### 5.2. Alpine Example: Use Package Manager Flags

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates curl
~~~

`apk add --no-cache` is the standard way to avoid keeping apk's persistent index cache in the image filesystem. Do not blindly copy `apt-get` patterns onto Alpine, as each package manager behaves differently.

### 5.3. When Unpacking/Deleting Archives, Avoid Spanning Multiple Layers

Suppose an archive was brought into a stage:

~~~dockerfile
FROM alpine:3.21
COPY bundle.tar.gz /tmp/bundle.tar.gz
RUN mkdir -p /opt/app \
    && tar -xzf /tmp/bundle.tar.gz -C /opt/app \
    && rm /tmp/bundle.tar.gz
~~~

**Note:** Even though extraction and deletion share one `RUN`, `bundle.tar.gz` was already `COPY`ed in **the preceding layer**, so the archive's bytes can still exist in the image. For large archives, use another strategy:

- Multi-stage: archive lives only in the prep stage; runtime uses `COPY --from` for extracted files only.
- `ADD` for a verified **local tar archive**, if you want automatic extraction without storing a separate archive file in the final filesystem.
- Appropriate BuildKit mount/build-context mechanisms for stricter artifact optimization.

**Key lesson:** "Combining cleanup into the same `RUN`" reclaims only files **created inside that same layer**; it does not retroactively erase bytes written to an earlier layer.

## 6. When Should `RUN` Be Split into Independent Steps?

Stuffing an entire Dockerfile into one `RUN` has drawbacks too:

~~~dockerfile
# Illustrative pattern — do not apply mechanically
RUN install-system-deps \
    && install-app-deps \
    && compile-app \
    && run-tests \
    && copy-artifacts \
    && clean-everything
~~~

This is **pseudocode**; those command names are not built-in tools. One small source edit forces the entire block to rerun, and logs become difficult to dissect on failure.

Split by **unit of change and cost**:

~~~dockerfile
# Conceptual pattern for a project that actually defines these scripts
COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN npm run build
RUN npm test
~~~

When only source changes, dependency installation can reuse cache while build and tests rerun against the new code. Whether `npm test` runs inside the Dockerfile or in a separate CI step is a design choice: many teams run tests in a separate build stage so test tools and artifacts stay out of the runtime image.

| When to combine | When to split |
| --- | --- |
| Updating package index and installing packages needing that index. | Installing source-independent dependencies vs. compiling frequently changing source. |
| Creating temporary files, processing them, and cleaning up **in the same step**. | Testing and packaging with differing inputs/cadences when splitting helps caching and observability. |
| Steps producing a single artifact whose intermediate states have no standalone value. | Expensive, independent steps whose results are worth reusing. |
| Short, easy-to-verify command chains serving one cohesive purpose. | Steps with distinct responsibilities or needing separate logs and timings. |

**Decision criterion:** Split when cache reuse or clarity pays off; combine when intermediate data must not be committed and actions form one logical unit. Never force a single rule onto every Dockerfile.

## 7. Multi-Stage Builds: Optimize What Is Shipped, Not Just Build Layers

When an app needs compilers, test frameworks, or hundreds of packages to build yet needs only built artifacts to run, **multi-stage builds** are far more effective than cramming `RUN` commands inside one stage.

Example for a frontend app whose `npm ci` and `npm run build` produce `dist/`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /src/dist/ /usr/share/nginx/html/
EXPOSE 80
~~~

This is a **pattern for projects with build tooling emitting `dist/`**, not a runnable image if source/manifests are absent. For deployment, address Nginx config, SPA routing, ports, non-root users, base image versions, and digest pinning.

~~~mermaid
flowchart LR
    A["Build stage<br/>Node/npm, source, tests, build cache"] -->|"COPY --from=build /src/dist"| B["Runtime stage<br/>Nginx + static files"]
    C["node_modules / compiler / temp files"] -. "Not carried to final stage" .-> B
~~~

Benefits:

1. **Shrinks runtime image scope:** ships only artifacts and needed runtime dependencies.
2. **Keeps build tools out of the final image** since the final stage starts fresh rather than inheriting the build stage.
3. **Reduces attack surface and transfer size** when paired with a suitable runtime base.
4. **Reuses cache for dependency installation** inside the build stage.

**Caution:** Build stages and caches can still persist on the builder as cached data. Multi-stage builds do not make it safe to `COPY` secrets into a build stage and risk leaking them on build hosts, registry caches, or logs. Never put secrets into any stage's layers.

## 8. Shrinking the Build Context with .dockerignore

Slow builds often stem not from layers, but from **data sent to the builder**: massive repositories, local `node_modules`, logs, old artifacts, `.git` directories, or unrelated datasets.

Example `.dockerignore` placed at the build context root:

~~~dockerignore
.git
node_modules
dist
coverage
*.log
.env
.env.*
secrets/
tmp/
~~~

Effects:

- Excludes unneeded files from the context sent to the builder.
- Reduces the risk of `COPY . .` pulling in dev files and credentials.
- Stops volatile non-build files from causing spurious cache misses.

**Do not copy this example blindly:** If building from a pre-built `dist/` artifact, do not ignore `dist` and then `COPY dist/ ...`. If the builder requires Git metadata for versioning, design a controlled input mechanism with security limits. Inspect the actual Dockerfile and exclude only what is genuinely unneeded.

### The Dockerfile Directory Is Not Automatically the Context Root

~~~bash
docker build -f deploy/Dockerfile -t myapp:test .
~~~

Here `deploy/Dockerfile` supplies the build definition, yet the trailing `.` sets the build context. `COPY package.json ...` reads from the context, **not relative to `deploy/`**. Always verify this before assuming a file edit should or should not have invalidated the cache.

## 9. BuildKit Cache Mounts: Reusing Downloads Without Shipping Them in Images

A step cache hit skips a step completely; a **cache mount** helps when a step **still has to execute** yet the package manager can reuse previously downloaded contents.

Example with npm in a build stage:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --cache /root/.npm --prefer-offline

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

In this example:

- `RUN --mount=type=cache,target=/root/.npm` tells BuildKit to attach a cache region while `RUN` executes.
- npm can reuse tarballs and metadata in that cache when the lockfile or install step changes.
- Cache mount contents **do not automatically become part of the final filesystem layer**.
- If the builder is fresh or cache was pruned, the install step must still succeed with proper registry access.

**Do not confuse the two cache layers:**

| Cache type | What does a cache hit mean? | When is it useful? |
| --- | --- | --- |
| **BuildKit step result cache** | Builder skips the entire step and reuses its prior output. | Instruction and inputs are unchanged. |
| **Cache mount (e.g., npm)** | Step reruns yet reuses downloaded data from prior runs. | Lockfile changed slightly; shared/unchanged packages can be reused. |

A cache mount is **mutable builder state**, not an immutable trusted source of truth. Sharing and locking between concurrent jobs may require options like `sharing=locked` for tools unsafe under concurrent writes. Never assume a cache mount always exists or exports automatically alongside layer caches.

### Examples for Other Package Managers

With Go, a stage can use:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/app .
~~~

This requires valid Go modules and a matching toolchain/base image. It **separates module downloads from source edits**, while leveraging both module and compiler caches. Align the Go version with `go.mod` and target architecture.

Never reuse the same cache mount target path blindly across different package managers: each tool has distinct directories and locking semantics.

## 10. Optimizing Cache in CI/CD: Local, Registry, and Trust Boundaries

On a developer machine, the builder retains cache across runs. In CI, jobs often spin up fresh runners, eliminating local cache reuse. BuildKit/Buildx supports **cache import/export** mechanisms for compatible environments.

Example using a registry cache:

~~~bash
# TEMPLATE ONLY: requires login, a real registry, and push permissions;
# do not run verbatim as example.invalid is a placeholder.
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=max \
  --tag registry.example.invalid/team/app:1.0 \
  --push \
  .
~~~

Key details:

- `--cache-from` instructs the builder to attempt fetching cache from external storage.
- `--cache-to` exports cache on a successful build, within backend/driver capabilities.
- `mode=max` saves cache for more intermediate steps/stages than `mode=min`, at the expense of larger cache storage and potentially broader cached data.
- `--push` publishes the resulting image to the registry; this example **is not meant for local lab runs**.

**Prerequisites:** Dockerfile frontend, Buildx driver, image store, and registry must all support the chosen exporter/importer. Certain Docker driver setups require the containerd image store for specific cache backends; never copy the command assuming it works identically on every Docker Desktop or Engine install.

### Never Pull Untrusted Cache into Sensitive Builds

Registry caches or cross-branch caches can be altered by accounts with write access. In CI/CD, govern:

- Who can **push caches** for release branches and who can **import caches**.
- Separating caches used by untrusted PR jobs from jobs holding signing/push privileges.
- Retention windows, quotas, cleanup policies, and traceability.
- Runner privileges, registry permissions, and credentials.

Caches are neither signatures, attestations, nor proof of clean images. Combine them with lockfiles, source verification, SBOMs, provenance, vulnerability scanning, and release policies.

## 11. Securing Secrets While Optimizing Caches and Layers

A dangerous anti-pattern:

~~~dockerfile
# DO NOT DO THIS: secret can persist in image layers/history/cache
FROM alpine:3.21
COPY access-token.txt /tmp/access-token.txt
RUN echo "using secret" && rm /tmp/access-token.txt
~~~

Because `COPY` created a filesystem layer containing the secret file, deleting it in a later layer does not erase it from the image or build data. Likewise, passing tokens via `ARG` or `ENV` risks exposing values through metadata, logs, or history.

With BuildKit, use a **secret mount** for steps needing a secret during build time:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_credential \
    test -s /run/secrets/build_credential
~~~

This `RUN` only illustrates that a secret can appear **temporarily during the build step**; the build fails unless a valid secret is supplied. It neither prints the value nor saves it to artifacts.

A real workflow supplies `--secret id=build_credential,src=...` using an out-of-context file and CI secret governance; avoid copying secret files into the context just to build.

### Secrets and Cache Invalidation

The contents of a BuildKit secret mount **are generally omitted from the `RUN` step's cache key**. Rotating a secret may leave a cached step hitting cache instead of rerunning. Understand this as an intentional property—not a bug to "fix" by stuffing secrets into `ARG`.

If build outputs must change when credentials or security configs rotate, design a **non-sensitive** input to drive invalidation or restructure the pipeline. Never print secrets to logs, write them into package caches, or bake them into final images.

## 12. Measurement: Cache Hits, Duration, Size, and Shared Storage

A Dockerfile change counts as an optimization only when it achieves a concrete goal. Measure before and after under identical conditions:

~~~bash
# Observe which steps execute and which reuse cache
docker build --progress=plain -t myapp:measure .

# Inspect images and layer history
docker image ls myapp
docker image history myapp:measure
docker image inspect --format 'Size={{.Size}} Layers={{json .RootFS.Layers}}' myapp:measure

# Inspect Docker Engine storage breakdown
docker system df --verbose
~~~

`myapp` and `myapp:measure` are illustrative names; you need a matching Dockerfile and context. With a Buildx builder, `docker buildx du` can inspect build cache usage on the selected backend.

### Do Not Confuse Size Metrics

| Metric | Interpretation | Common pitfall |
| --- | --- | --- |
| `SIZE` from `docker image ls` | Image size reported by Docker. | Not unique disk bytes per image when layers are shared. |
| `RootFS.Layers` | List of filesystem layer DiffIDs. | Not a 1-to-1 list of instructions or cache records. |
| `docker image history` | History entries and reported sizes per image. | Metadata-only instructions exist; history does not map 1-to-1 to layers. |
| `docker system df --verbose` | Docker disk usage by object type and shared/reclaimable space. | Accounting depends on storage/backend; does not map literally to host disk layout. |
| `docker buildx du` | Cache usage for the selected builder. | Build cache can persist even after final images are deleted or untagged. |
| Build duration | Actual wall-clock time on a specific runner, network, and cache state. | Cold builds, warm builds, CPUs, and networks yield vastly different numbers. |

### A Sound Measurement Experiment

Repeat the same test matrix:

1. **Cold build**: builder lacks relevant cache (or no cache imported).
2. **Warm build**: exact repeat with no source changes.
3. **Source-only edit**: dependency cache should stay valid.
4. **Manifest/lockfile-only edit**: dependency installation should recompute.
5. **Base image or platform change**: re-evaluate cache scope and outputs.

Record durations, `CACHED`/executed steps, image sizes, registry transfers, and cache usage. Avoid drawing sweeping conclusions from a single run on an unstable CI runner or network.

## 13. Self-Contained Lab: Seeing Cache Hits/Misses with Two Text Files

This lab requires only a Linux Docker Engine and `alpine:3.21`. No host Node or Go installation is needed. Run on a **local Docker Engine or authorized lab environment**, away from production contexts.

### Step 1 — Create the Build Context

In a new `layer-cache-lab/` directory, create four files:

~~~text
layer-cache-lab/
├── Dockerfile
├── deps.txt
├── app.txt
└── .dockerignore
~~~

Contents of `deps.txt`:

~~~text
dependency-set-v1
~~~

Contents of `app.txt`:

~~~text
hello-app-v1
~~~

Contents of `.dockerignore`:

~~~dockerignore
.git
*.log
tmp/
~~~

### Step 2 — Write a Dockerfile with Two Clear Cache Boundaries

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work

# This section mirrors an infrequently changing dependency step
COPY deps.txt ./deps.txt
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt

# This section mirrors frequently changing application code
COPY app.txt ./app.txt
RUN cat deps-result.txt app.txt > result.txt

CMD ["cat", "/work/result.txt"]
~~~

Concept:

- `RUN tr ...` simulates work depending on `deps.txt` without depending on `app.txt`.
- `RUN cat ...` produces the final artifact, depending on both dependency output and source.
- Splitting these steps **demonstrates cache boundaries**, rather than aiming to minimize layer count.

### Step 3 — First Build

From the directory containing `layer-cache-lab/`:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

Container output will look like:

~~~text
DEPENDENCY-SET-V1
hello-app-v1
~~~

The first build may pull Alpine from the registry; uncached steps execute.

### Step 4 — Rebuild Without Changing Inputs

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
~~~

Check BuildKit logs: most steps should report `CACHED` because inputs did not change. This is a *warm build*. Never assume a builder always holds cache: cache can be pruned or reside on another builder.

### Step 5 — Edit Only `app.txt`

Update `layer-cache-lab/app.txt`:

~~~text
hello-app-v2
~~~

Rebuild:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

What to observe:

- `COPY deps.txt` and `RUN tr ...` **retain cache hits**.
- `COPY app.txt` and `RUN cat ...` process the new input.
- Output still starts with `DEPENDENCY-SET-V1`, while the app line switches to `hello-app-v2`.

### Step 6 — Edit `deps.txt`

Update `layer-cache-lab/deps.txt`:

~~~text
dependency-set-v2
~~~

Rebuild and run:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

`COPY deps.txt` and `RUN tr ...` reflect the new input; downstream dependent steps re-evaluate cache against the updated state. Output now looks like:

~~~text
DEPENDENCY-SET-V2
hello-app-v2
~~~

### Step 7 — Test the Anti-Pattern and Compare

For learning purposes only, replace the first group of instructions with:

~~~dockerfile
COPY . .
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt
RUN cat deps-result.txt app.txt > result.txt
~~~

When `app.txt` changes, the input to `COPY . .` changes, risking re-execution of `RUN tr ...` afterward **even though `deps.txt` stayed unchanged**. Compare logs between the two layouts to see why cache boundaries matter more than instruction counts.

To run a clean side-by-side test, reset both text files to their starting state, keep both Dockerfile variants in your lab environment, and build sequentially under identical conditions. You do not need to wipe system-wide caches to observe this effect.

### Step 8 — Clean Up Lab Resources Only

~~~bash
docker image ls layer-cache-lab
docker image history layer-cache-lab:1.0
docker image rm layer-cache-lab:1.0
~~~

`docker image rm` removes the lab image reference once no containers hold it; **build cache may remain**. Never run `docker system prune -a` or `docker builder prune -a` on a shared Docker Engine just to clean up an exercise.

## 14. Real-World Case: Losing Cache on Every Single-Line Code Edit

Suppose CI runs:

~~~bash
docker build --progress=plain -t api:ci .
~~~

Original Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
RUN npm run build
CMD ["node", "dist/main.js"]
~~~

Problem: every commit touching `src/` changes `COPY . .`, invalidating all subsequent steps. Revised Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --cache /root/.npm --prefer-offline
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist/ ./dist/
USER node
CMD ["node", "dist/main.js"]
~~~

**This is a template to adapt per project**, not a universal drop-in configuration. It assumes `npm run build` outputs `dist/main.js`, runtime requires only production dependencies, and the `node` UID has proper file permissions. Verify any extra runtime assets outside `dist` are copied and versions are properly pinned.

From this template, the team can evaluate:

1. Copying `package*.json` early keeps install cached across source edits.
2. Cache mount lets npm reuse tarballs when install must rerun.
3. Multi-stage separates build tools from runtime artifacts.
4. Running `npm ci --omit=dev` in runtime can be slow and repetitive; for high optimization needs, evaluate building dependency trees in a dedicated stage—**never assume copying `node_modules` directly is always compatible across arbitrary base images or architectures**.
5. `USER node` drops privileges without replacing other runtime security controls.

**Trade-off:** Installing in the runtime stage adds build time, yet helps restrict installed modules to production dependencies. You cannot judge "optimal" solely from layer count or `RUN` count; measure final image size, cold/warm build times, correctness, and security.

## 15. Diagnosing Optimization Attempts That Fall Short

| Symptom | Hypothesis to check | Fix |
| --- | --- | --- |
| Source edits rerun `npm ci` | `COPY . .` precedes install or manifests changed. | Copy manifests/lockfile first; source afterward; read BuildKit logs. |
| Builds stay slow on identical repeats | Different builder, pruned cache, cache-disabling flags, volatile inputs. | Check builder/context, `--no-cache`, `ARG`, `.dockerignore`, CI policy. |
| Cache hits yet dependencies are stale | Install step was reused; external registries are not observed inputs. | Intentionally update lockfiles/base/deps; schedule periodic rebuilds. |
| Image remains large after `RUN rm -rf` | Data sits in an earlier layer or build tools remain in runtime. | Combine create/cleanup in the same `RUN` when suitable; use multi-stage to pick artifacts. |
| More layers yet faster builds | Cache boundaries better match change frequency. | Accept extra layers when size, clarity, and overall efficiency improve. |
| One long `RUN` is hard to maintain | Unrelated tasks were merged and invalidate together. | Split by dependency/build/test groups; keep paired temp-file cleanup in one `RUN`. |
| Cache mount fails to cut time | No reusable packages, wrong path, empty cache, or switched builder. | Verify package manager cache path and logs; measure across multiple runs. |
| `COPY` reports file not found | Source ignored or wrong build context. | Check build context path, `.dockerignore`, and stage sources. |
| CI registry cache fails to import/export | Driver/backend or registry permissions unsupported, wrong ref. | Check Buildx driver, image store, auth, cache ref, and storage policies. |
| Multi-stage runtime misses libraries | Copied binary without shared libs or runtime assets. | Check actual dependencies, base runtime, and architecture; run integration tests. |
| Secret still appears in image history | Secret passed via `COPY`/`ARG`/`ENV` or written by scripts. | Remove secret from pipeline, rotate exposed credentials, use secret mounts properly. |
| Cache prune slows down the whole team | Broad prune run on a shared builder. | Set monitored retention/budgets; prune only approved objects. |

### Evidence-Driven Investigation Workflow

1. **Identify the active Docker context and Buildx builder.** If CI and laptops use different builders, differing cache hits are normal.
2. **Read `--progress=plain` logs.** Which steps actually reran? Which showed `CACHED`?
3. **Check inputs.** Sources/manifests/lockfiles, `ARG`/`ENV`, base image/platform, context, and ignore files.
4. **Check cache type.** Step cache, cache mount, or registry cache—each has a different lifecycle.
5. **Measure size and correctness.** Does the image contain the right artifacts and dependencies? Do tests pass and does the app start?
6. **Adjust one build boundary at a time.** Compare cold/warm builds and operational costs before concluding.

## 16. Self-Check Questions

**Question 1.** Can a ten-line Dockerfile produce only a few filesystem layers?

*Hint:* Yes. Not every instruction creates a filesystem layer; many modify metadata/config, and BuildKit applies its own caching model.

**Question 2.** Why does `COPY . .` before `RUN npm ci` usually reduce cache reuse when source changes?

*Hint:* The entire copied context becomes an input to the install step; editing source alters the upstream snapshot and forces install to rerun.

**Question 3.** Why should `apt-get update` and `apt-get install` be placed in the same `RUN`?

*Hint:* It avoids decoupling package index state from installation, while letting you delete the index in the same layer rather than retaining it in a prior layer.

**Question 4.** If you `COPY big.tar.gz` into an image, `RUN tar -xzf`, and delete the tarball in the same `RUN`, are the archive's bytes guaranteed gone from the image?

*Hint:* No. The file already lives in the `COPY` layer; deleting it in a later layer does not erase bytes from the earlier layer.

**Question 5.** Two Dockerfiles produce the same number of final layers. One hits cache well on source edits, while the other reinstalls dependencies. Which is better?

*Hint:* It depends on goals, though better cache hits usually cut build time; still evaluate size, correctness, and clarity.

**Question 6.** When `RUN --mount=type=cache,target=/root/.npm` is used, does the npm cache automatically reside in the runtime image?

*Hint:* No. A cache mount is mutable builder data used during the build step and is not committed into final filesystem layers.

**Question 7.** Does changing the contents of a BuildKit secret guarantee the corresponding `RUN` step reruns?

*Hint:* No. Secret mount contents are normally excluded from cache keys. Design cache invalidation using non-sensitive inputs when required.

**Question 8.** Why are multi-stage builds better than trying to pack build and runtime steps into one `RUN`?

*Hint:* The runtime stage can contain only runnable artifacts and runtime dependencies, keeping compilers, source, and build tools out of the final image.

**Question 9.** Why should you avoid summing `SIZE` across all rows of `docker image ls` to determine disk consumption?

*Hint:* Images can share layers and multiple tags can reference the same image ID; inspect `docker system df --verbose` too.

**Question 10.** In CI, should a registry cache written by an untrusted pull request be imported directly into a release job holding signing/push credentials?

*Hint:* Not by default. Isolate caches along trust boundaries, restrict write/import permissions, and verify release artifacts independently.

## 17. Balanced Dockerfile Design Checklist

Before marking a Dockerfile as "optimized," verify:

- [ ] Build context is tightly scoped; `.dockerignore` excludes extra files and unnecessary secrets.
- [ ] Manifests/lockfiles and dependency installation appear before frequently changing source, matching the project's real dependency graph.
- [ ] Operations creating and cleaning temporary data stay in the **same layer** when needed to avoid carrying dead bytes.
- [ ] The Dockerfile does not cram independent steps into one giant `RUN` solely to lower layer counts.
- [ ] Multi-stage builds are used when runtime does not need compilers, source, or test tools.
- [ ] Cache mounts point to the right package manager target, and builds still succeed when the cache is empty.
- [ ] CI caches define clear import/export, permissions, and retention policies.
- [ ] No secrets are stored via `COPY`, `ARG`, or `ENV`; BuildKit secret/SSH mounts are used when genuinely needed.
- [ ] Base images and dependencies have controlled versions, security updates, and proper provenance.
- [ ] Cold builds, warm builds, source-only rebuilds, image size, and runtime correctness have all been measured.

This checklist is a **review guide**. Very small projects may not need multi-stage builds or registry caches; large projects may require more advanced BuildKit/CI workflows. Appropriateness matters more than checking every technique on paper.

## 18. Summary

**Layer count is not a standalone optimization metric.** What must be balanced is runtime image size, build duration, Dockerfile clarity, cache reusability, reproducibility, and security. Neither merge all `RUN` commands blindly nor split every trivial command into its own layer. Group operations by **responsibility and data lifecycle**, order source files by **change frequency**, use multi-stage builds to restrict final artifacts, and leverage BuildKit caching deliberately.

In real Docker systems, build a habit of **measuring with BuildKit logs and image/storage metrics** before and after every change, alongside functional testing. A maintainable, easy-to-explain Dockerfile consistently delivers more sustainable value than a "minimum-layer" Dockerfile that is hard to debug and prone to data leaks.

## Official References

- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): layer ordering, `.dockerignore`, cache mounts, and external cache.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): cache hit/miss conditions, source checks, and limits.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): cache import/export options and driver requirements.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build and runtime stages with `COPY --from`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY`, `WORKDIR`, BuildKit mounts, and Dockerfile frontends.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): build context and `.dockerignore`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts and SSH mounts.
- [Docker Docs — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) and [docker system df](https://docs.docker.com/reference/cli/docker/system/df/): inspecting image layers and storage usage.
