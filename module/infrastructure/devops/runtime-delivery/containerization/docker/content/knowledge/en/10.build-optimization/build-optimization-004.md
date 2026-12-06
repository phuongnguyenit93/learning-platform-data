# Separating Dependency Installation from Frequently Changing Source Code

In a Node.js, Python, Go, or Java project, editing a single line of application code can force Docker to redownload all dependencies if the Dockerfile orders its steps poorly. For large projects or busy CI pipelines, this increases build times, network bandwidth, and operational costs. The key technique is to **copy dependency declaration files first, install dependencies, and only then copy frequently changing source code**.

This lesson belongs to the **Build Optimization** chapter of the Docker module. It focuses on Dockerfiles, Docker/BuildKit caching, lockfiles, `.dockerignore`, cache mounts, and hands-on examples. The goal is to cut repetitive build work while maintaining reproducibility and supply-chain security. Cache optimization must be grounded in **the inputs to each build step**, not merely the line count of a Dockerfile.

## 1. The Problem: Why Does Editing Source Code Reinstall Dependencies?

Suppose a project has the following structure:

```text
shop-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── server.js
└── src/
    ├── products.js
    └── orders.js
```

A simple Dockerfile is often written like this:

```dockerfile
FROM node:24-alpine
WORKDIR /app

COPY . .
RUN npm ci --omit=dev

CMD ["node", "server.js"]
```

If `server.js` changes, `COPY . .` receives different inputs. Its result no longer matches the prior cache, so the `RUN npm ci --omit=dev` step after it must rerun too. This happens even though `package.json` and `package-lock.json` did not change—meaning **the desired dependency set is still identical**.

Reorganized:

```dockerfile
FROM node:24-alpine
WORKDIR /app

# Copy only dependency metadata first.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Application source code is copied after dependency installation.
COPY . .

CMD ["node", "server.js"]
```

When only `server.js` or `src/orders.js` is edited, Docker can **reuse the dependency installation result** because the inputs to `COPY package.json package-lock.json ./` and `RUN npm ci --omit=dev` have not changed. The subsequent `COPY . .` and steps depending on source code will rerun.

Both Dockerfiles can yield equivalent runtime behavior, yet build times after code edits differ dramatically.

## 2. Caching Mechanism: Why Does Instruction Order Affect Speed?

BuildKit constructs a graph of build steps, tracks inputs, and can reuse previously computed results. In a linear Dockerfile sequence, the output of an earlier step feeds into the next. When a step changes, downstream dependent steps can lose their cache.

```mermaid
flowchart TD
    subgraph BAD["Unoptimized ordering"]
        B1["FROM base image"] --> B2["COPY all code + manifests"]
        B2 --> B3["RUN install dependencies"]
        B3 --> B4["RUN build application"]
    end
    subgraph GOOD["Optimized ordering"]
        G1["FROM base image"] --> G2["COPY manifest + lockfile"]
        G2 --> G3["RUN install dependencies"]
        G3 --> G4["COPY application code"]
        G4 --> G5["RUN build application"]
    end
    C["Edit a source file"] -.-> B2
    C -.-> G4
```

### What Determines a Cache Key?

You can picture BuildKit checking the **instruction**, **build configuration**, **direct inputs**, and **prior dependent steps**. Practical notes:

| Instruction or input | Typical impact on caching |
| --- | --- |
| `FROM node:24-alpine` | Base image establishes foundation layers; an updated base image can change downstream step results |
| `COPY package.json package-lock.json ./` | Contents and relevant metadata of copied files participate in cache lookup; editing the lockfile invalidates this step |
| `RUN npm ci --omit=dev` | Result can be reused when the command and input state still match |
| `COPY . .` | Cache can miss whenever any copied file in the build context changes |
| `RUN npm run build` | Depends on source code and earlier steps; when code changes, the app usually must rebuild |
| `ARG`, `ENV`, platform config | Used values and scope can alter the cache of dependent steps |
| `.dockerignore` | Narrows files sent and included in `COPY`, preventing unrelated changes from busting the cache |

**Do not oversimplify the cache rule as "every Dockerfile instruction always creates one layer."** Some instructions update metadata, BuildKit can optimize the build graph, and mount/bind operations have their own caching nuances. What matters is **isolating dependency-installation inputs from frequently changing source code**.

Nor does Docker poll npm/PyPI/Maven servers in real time on every cache check for `RUN`. If the cache for `RUN npm ci` remains valid, that step can be reused even if the registry has published newer packages. Dependency updates must be managed via lockfiles, base image update policies, and intentional rebuild workflows.

### Is Mtime a Decisive Factor?

For standard `ADD`/`COPY` cache checks, **changing only a file's modification time (mtime) does not necessarily invalidate the cache**; BuildKit cares about input data and relevant metadata. Therefore, test with **actual content changes** rather than relying solely on `touch` to prove caching works.

## 3. Dockerfile Ordering Rules

A generally effective order:

1. **Choose a suitable base image** and place rarely changing setup early.
2. **Copy dependency declaration files and lockfiles**, along with any config files that genuinely affect dependency installation.
3. **Run the dependency installation command**; optionally use a BuildKit cache mount to keep package download caches.
4. **Copy frequently changing application source code and assets**.
5. **Compile/build/test** artifacts that depend on source code.
6. **Package the runtime image** with only required artifacts and dependencies, if using multi-stage builds.

This is the principle of **placing stable steps before frequently changing steps**, provided the order remains valid for dependencies.

Node example:

```text
package.json + package-lock.json  ──► npm ci ──► node_modules
                                                        │
server.js + src/ + assets/  ────────────────────────────┼──► build/run
```

If build configuration files or code-generation scripts are required inputs to dependency installation, include those exact files before `RUN`. The goal is not "preserving cache at all costs," but **valid caching** when inputs truly remain unchanged.

## 4. Hands-On Node.js Lab: Observing Cache Before and After Code Edits

This lab uses Node.js and Express to demonstrate installing packages from npm. It requires a Docker Engine supporting BuildKit and access to the npm registry. To run the project setup commands below, the development machine needs Node.js/npm; otherwise, you can initialize the project files inside a Node container and copy the results back to the host using an appropriate mechanism.

### Step 1. Create the Project and Lockfile

In a new directory named `cache-lab`:

```bash
mkdir cache-lab
cd cache-lab
npm init -y
npm install express@5 --save-exact
```

`npm install` creates/updates `package.json` and `package-lock.json`. **Keep both files** in the repository. The lockfile records resolved versions, allowing `npm ci` to install a consistent set of dependencies under matching execution conditions.

Create `server.js`:

```javascript
const express = require("express");
const app = express();

app.get("/healthz", (req, res) => {
  res.json({ status: "ok", version: "v1" });
});

app.listen(3000, "0.0.0.0", () => {
  console.log("listening on port 3000");
});
```

This is a minimal HTTP API. Express is the dependency, while `server.js` is the application code we will modify to observe cache behavior.

### Step 2. Create `.dockerignore`

```dockerignore
node_modules
.git
.env
.env.*
.npmrc
coverage
dist
tmp
*.log
npm-debug.log*
```

Rationale:

- `node_modules` on a developer machine may target a different OS/CPU than the image being built. It also bloats the context, introduces unwanted packages into the image, and churns the `COPY . .` cache due to host npm activity.
- `.git`, logs, coverage, and temporary build files are typically **not inputs** for the runtime image in this example.
- `.env` may contain secrets. Never put secrets into an image via `COPY`; use an appropriate secret/config mechanism at deployment time.

Do not put `package-lock.json` in `.dockerignore` for this lab, because the Dockerfile needs it to run `npm ci`.

### Step 3. Write a Dockerfile with Dependency Caching

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app

# When package manifest/lockfile are unchanged, install step can be reused.
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev

# Frequently changing source code enters only after dependencies.
COPY . .

EXPOSE 3000
USER node
CMD ["node", "server.js"]
```

In this simple lab, Express is a runtime dependency, so `npm ci --omit=dev` fits. For projects requiring TypeScript, bundlers, or build tools in `devDependencies`, a **build stage** must install the dependencies needed to build; do not mechanically apply `--omit=dev` and expect `npm run build` to work.

`RUN --mount=type=cache,target=/root/.npm` uses a **BuildKit cache mount** to reuse downloaded npm contents. It complements `RUN` result caching rather than replacing dependency-layer separation. We will distinguish these two cache types later.

### Step 4. First Build

```bash
docker build --progress=plain -t cache-lab:1.0 .
```

The first build typically pulls the base image (if not yet present), sends non-ignored files, executes `npm ci`, and stores the results. Exact duration depends on network speed, cache state, CPU architecture, and dependency count.

Test run:

```bash
docker run --rm -p 127.0.0.1:18080:3000 cache-lab:1.0
```

In another terminal:

```bash
curl http://127.0.0.1:18080/healthz
```

Example output:

```json
{"status":"ok","version":"v1"}
```

To continue, stop the test container with `Ctrl+C` in the running terminal.

### Step 5. Edit Only Application Code and Rebuild

In `server.js`, change `version: "v1"` to `version: "v2"`; **do not modify `package.json` or `package-lock.json`**.

Run again:

```bash
docker build --progress=plain -t cache-lab:1.0 .
```

When cache persists and relevant inputs remain unchanged, BuildKit logs may look like:

```text
... COPY package.json package-lock.json ./
... CACHED
... RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev
... CACHED
... COPY . .
... DONE
```

This is an **illustrative log shape**, not fixed output across Docker versions or step numbering. The key confirmation is that **dependency installation did not rerun**, while the source-copy step produced a new result.

Run the new image again to confirm `version` changed:

```bash
docker run --rm -p 127.0.0.1:18080:3000 cache-lab:1.0
```

Query the endpoint from another terminal, then stop the container when done.

### Step 6. Change Dependencies and Observe Targeted Cache Misses

When **intentionally updating dependencies**:

```bash
# Example: add middleware to project dependencies:
npm install cors@2 --save-exact
docker build --progress=plain -t cache-lab:1.0 .
```

Now `package.json` and `package-lock.json` have changed. The `COPY` step for those two files loses its cache, and `RUN npm ci --omit=dev` **must rerun** to update `node_modules`. This is a **proper** cache miss, because dependency inputs changed.

With the BuildKit cache mount, npm can reuse previously downloaded package tarballs; the work of installing and constructing `node_modules` still reruns. Do not treat `CACHED` as an unconditional goal: **caches must invalidate when appropriate**.

### Step 7. Clean Up Lab Objects When No Longer Needed

```bash
# Remove only the image created by this lab:
docker image rm cache-lab:1.0
```

Run this only when no containers reference the image and you no longer need the artifact. There is no need to wipe all BuildKit cache or run `docker system prune` to complete the lab.

## 5. Two Types of Cache to Distinguish: Instruction/Layer Cache vs. Cache Mount

This is core knowledge when working with BuildKit:

| Aspect | Build step result cache | Cache mount `RUN --mount=type=cache` |
| --- | --- | --- |
| What is reused | Result of a build step when inputs/command still match | Data stored inside a cache directory across command executions |
| Example | `RUN npm ci` shows `CACHED` and does not execute | npm reruns yet finds previously downloaded packages in `/root/.npm` |
| When source changes after dependencies | Usually reuses the install step if manifest/lockfile stay unchanged | Not strictly needed since `RUN` does not rerun |
| When lockfile changes | Install step must rerun | Can reduce network traffic using packages still in the download cache |
| Part of the runtime image? | Files written to the corresponding stage's layer | **Does not** become image content merely by existing in the cache mount |
| Guaranteed to persist? | No; may be garbage-collected, pruned, or unshared across builders | No; contents can be evicted and must not be treated as a mandatory data source |

Example:

```dockerfile
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

When the command **must rerun**, the cache mount increases the chance of reusing downloaded packages. But when all inputs still match and the step cache persists, BuildKit skips `npm ci` altogether.

**Never use a cache mount as the sole storage for an artifact.** If the application needs a library at runtime, that library must be installed into the stage's filesystem and carried into the runtime image properly; `/root/.npm` holds only the package manager's cache.

### Choosing the Right Cache Target per Tool

| Tool | Common cache mount path | What must still end up in the image |
| --- | --- | --- |
| npm | `/root/.npm` when installing as root in the build stage | `node_modules` or built artifacts |
| pip | `/root/.cache/pip` when pip uses this cache | Packages installed into the Python/runtime environment |
| Go | `/go/pkg/mod` for module downloads; `/root/.cache/go-build` for build cache | Final compiled binary |
| Maven | `/root/.m2` | Built JAR/WAR or runnable artifacts |
| Gradle | `/root/.gradle` | Built artifacts and required runtime dependencies |

Paths depend on the image, user, and package manager configuration; if switching to a non-root user in the build stage, adjust ownership/permissions and cache paths accordingly.

## 6. `.dockerignore`: Shrinking Context and Avoiding Unrelated Invalidation

The build context is the set of files sent/supplied to the builder for a build invocation. With `COPY . .`, a new log file, developer-machine cache file, or changed `node_modules` directory can force `COPY` to recompute even though application source code is unchanged.

A proper `.dockerignore` helps to:

- Exclude files not involved in the build, shrinking context size and transfer times to remote builders.
- Prevent cache invalidation caused by temporary files, logs, test outputs, or host dependency directories changing.
- Reduce the risk of accidentally copying `.env`, private keys, or sensitive data into the image via `COPY . .`.
- Avoid pulling host OS/CPU artifacts—especially native libraries inside `node_modules`.

Example configuration for Node:

```dockerignore
.git
node_modules
coverage
dist
*.log
.env
.env.*
.npmrc
.npm
tmp
```

However, `.dockerignore` **is not a substitute for secret management**. If a build step genuinely needs a token to download private packages, use a BuildKit secret mount or SSH mount with appropriate access scope, rather than `ARG SECRET=...` or copying `.npmrc` with tokens into the image.

**Watch out for overly broad ignores:** ignoring `package-lock.json` will cause `COPY package.json package-lock.json ./` to fail due to the missing file. Ignoring a directory containing required build config files can leave the image incomplete. Ignore rules must match the Dockerfile's true inputs.

### Does Adding a New File Invalidate the Dependency Layer?

With an optimized Dockerfile:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
```

Adding `src/new-feature.js` or editing `README.md` (if not ignored) can invalidate `COPY . .`, yet **does not invalidate preceding steps**, provided other inputs and caches remain unchanged. If `README.md` is unnecessary in the image, ignore it or copy selectively to avoid triggering downstream rebuilds.

## 7. Equivalent Patterns in Python, Go, and Java

The principle is identical, though **dependency declaration files and install commands** vary by ecosystem.

| Ecosystem | Common dependency input files | Dependency prep/install step | Code copied afterward |
| --- | --- | --- | --- |
| Node.js/npm | `package.json`, `package-lock.json` | `npm ci` | `server.js`, `src/`, `public/` |
| Python/pip | `requirements.txt` or equivalent manifest/lockfile | `pip install -r requirements.txt` | `src/`, `app/` |
| Go | `go.mod`, `go.sum` | `go mod download` | `cmd/`, `internal/`, `pkg/` |
| Java/Maven | `pom.xml` and module POMs | `mvn dependency:go-offline` (where suitable) | `src/` |
| Java/Gradle | `settings.gradle*`, `build.gradle*`, version catalogs, lockfiles | Project-appropriate dependency resolution step | `src/` |

Never omit required files just to preserve cache. A monorepo with multiple packages, lockfiles, workspaces, or project references may require **manifests for every package** before installing dependencies. An install step is validly cached only when all files affecting the dependency graph are treated as inputs.

### 7.1. Python with `requirements.txt`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-input -r requirements.txt

COPY src/ ./src/
CMD ["python", "src/app.py"]
```

When only `src/app.py` is edited, `pip install` typically stays cached. When `requirements.txt` changes, that step reruns and the package download cache can help cut build time.

Practical conditions:

- `requirements.txt` should have managed versions; listing unpinned package names yields poorer reproducibility than proper lockfiles.
- If using tools like Poetry, uv, or pip-tools, copy **both the manifest, lockfile, and relevant resolver config files**.
- For local Python packages or dependencies declared from project source code, package installation may **genuinely depend on application code**. Adjust the Dockerfile to reflect the real dependency graph instead of forcing installation ahead of every `COPY`.
- Do not combine `pip install --no-cache-dir` with a cache mount if your aim is to leverage pip's download cache; `--no-cache-dir` disables pip's internal caching.

### 7.2. Go with `go.mod` and `go.sum`

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build

WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

`go mod download` can stay cached when editing only code in `cmd/` or `internal/`. Go's build cache helps reuse unchanged compilation results. To produce a complete runtime image, add a final stage along with any needed runtime assets or libraries.

If the project uses `go.work`, local `replace` directives, monorepo modules, or generated code affecting dependencies, copy sufficient configuration before the resolution step. A single-module snippet cannot be applied verbatim to every Go workspace.

### 7.3. Maven with `pom.xml`

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /project

COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B dependency:go-offline

COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2 \
    mvn -B -DskipTests package
```

This pattern helps Maven attempt to fetch dependencies and plugins declared in the POM before source changes. However, `dependency:go-offline` **does not guarantee 100% of dynamic dependencies, plugins, and goal-specific artifacts are downloaded**. Multi-module projects may need child module POMs and additional configuration files; offline builds can still fail if a dependency was not resolved.

With Gradle, `settings.gradle`, `build.gradle`, `gradle/libs.versions.toml`, lockfiles, and plugin configurations can jointly determine dependencies; identify exact inputs for your real project. Avoid creating a "download dependencies" step just for layering if that step inadvertently runs build tasks or expects uncopied source code.

## 8. Multi-Stage Builds: Keep Build Cache and Keep Runtime Images Lean

When an application needs compilers, TypeScript, bundlers, or build-only test tools, **multi-stage builds** separate build-time dependencies from runtime dependencies.

The example below is a **template for a Node project whose `npm run build` produces `dist/server.js`**, unlike the direct Express `server.js` lab in section 4:

```dockerfile
# syntax=docker/dockerfile:1

# Build stage: needs devDependencies for compiler/bundler.
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

# Separate stage: installs only runtime dependencies.
FROM node:24-alpine AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

# Runtime stage: carries only built artifacts and runtime dependencies.
FROM node:24-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps --chown=node:node /app/node_modules/ ./node_modules/
COPY --from=build --chown=node:node /app/dist/ ./dist/
COPY --chown=node:node package.json ./
USER node
CMD ["node", "dist/server.js"]
```

Characteristics:

- The `build` stage invalidates its install step only when manifests/lockfiles or prior inputs change; editing `src/` reruns `COPY . .` and `npm run build`.
- The `prod-deps` stage cares only about dependency inputs and can remain cached when source code changes.
- The `runtime` stage omits compilers, `devDependencies`, and full build source unless needed.
- Using the same Node/Alpine base across stages helps avoid certain native-module mismatches. For native dependencies, also consider ABI, CPU architecture, build environment, and actual runtime.
- Copy additional runtime assets, migrations, or config files if the application uses them; this example illustrates only the core pattern.

**Do not assume multi-stage is automatically faster for every build.** It primarily controls runtime image size and contents; build duration still depends on stage count, cache hits, compilation volume, and data sharing across stages.

## 9. BuildKit Caching in CI and Remote Builders

A developer machine's local cache can persist across builds. However, ephemeral CI runners spun up per job typically **lack cache from previous jobs**; even a well-separated Dockerfile may reinstall everything from scratch unless cache is transferred.

With Buildx and a supported registry, you can use **external cache**:

```bash
# Replace registry/repository names with a location where you have push permissions.
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:1.0 \
  --push .
```

Meaning:

- `--cache-from`: attempts to import cache previously saved to the registry.
- `--cache-to`: exports new cache after the build so subsequent jobs can reuse it.
- `mode=max`: can store cache for intermediate stages as well, useful in multi-stage builds while requiring attention to storage and access permissions.

This example requires a Buildx builder/driver supporting registry cache export, push/pull permissions, registry connectivity, and proper authentication. The first run with no existing cache still builds fully; caching pays off in subsequent runs.

**CI Security:** remote caches can contain build outputs or sensitive information if a Dockerfile ever wrote secrets into layers. Use BuildKit secret mounts for credentials, restrict who can read caches, and never export private caches to public registries. Cache exports are not a safe mechanism for distributing secrets.

### Supplying BuildKit Secrets Properly

If `.npmrc` with a token is needed to download private packages, illustrative pattern:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Build:

```bash
# .npmrc is provided via secret mount, not COPYed into the image.
docker buildx build \
  --secret id=npmrc,src=.npmrc \
  -t private-app:local \
  --load .
```

Still list `.npmrc` containing secrets in `.dockerignore` to prevent `COPY . .` from copying it. Use least-privilege tokens, handle logs carefully, and remember that secret contents **do not automatically invalidate the cache**; plan appropriate cache refreshes when permissions or package state change.

## 10. Cases Where Dependency Separation Is Non-Trivial

Not every project has just a single root lockfile:

| Case | What affects cache and dependencies | How to handle |
| --- | --- | --- |
| **Node monorepo workspaces** | Root lockfile, each workspace's `package.json`, package manager config | COPY all manifests before install; use workspace prune/deploy tools when appropriate |
| **Private packages** | Registry credentials, `.npmrc`/pip index/Maven settings | Provide secrets via BuildKit; identify config files that must participate in caching |
| **Local/file dependencies** | Packages referencing internal source code/directories | COPY needed local packages before install, accepting valid invalidation |
| **Generated code/schemas** | Plugins or code-generation outputs used during resolution/build | Place generation steps and inputs properly; do not assume only the lockfile matters |
| **Native dependencies** | Node/Python wheels/Go CGO tied to CPU/OS/libc | Build and cache per target platform; test the runtime binary |
| **Base image updates** | ABI, package manager, security patches, and base layer cache | Rebuild/test intentionally; do not preserve stale cache at the cost of missing patches |
| **Build ARG affecting install** | Registry URL, proxy, feature flags, env needed for dependencies | Place ARG/ENV close to where used and treat them as real inputs |
| **Dependency source changes while lockfile stays unchanged** | Registry/proxy or artifact from a mutable URL | Enforce checksums/digests and sources; plan forced rebuilds when necessary |

For example, a Node workspace with `packages/web/package.json` and `packages/shared/package.json`. Copying only root `package.json` and root lockfile before `npm ci` may omit workspace manifests or yield incorrect installs. Structure `COPY` around workspace dependencies, such as:

```dockerfile
# Illustrative layout; adapt to your actual monorepo structure.
COPY package.json package-lock.json ./
COPY packages/web/package.json ./packages/web/package.json
COPY packages/shared/package.json ./packages/shared/package.json
RUN npm ci
COPY . .
```

Avoid automatically copying **all** workspace folders before installing, because that pulls frequently changing code back into the cache key. However, if the package manager genuinely requires local package code or install-time build scripts, you must provide those inputs for a correct build.

## 11. Step-by-Step Cache Miss Diagnostics

When `npm ci`, `pip install`, or `go mod download` reruns unexpectedly, inspect in order:

1. **Read BuildKit logs:** build with `--progress=plain` to see which steps report `CACHED` and which execute.
2. **Inspect the Dockerfile:** does `COPY . .` precede dependency installation? Do `ARG`, `ENV`, `RUN`, or other steps alter inputs before install?
3. **Check manifests and lockfiles:** is any file modified automatically during build or host installs? Did the package manager version change?
4. **Check build context and `.dockerignore`:** are temporary files, logs, `node_modules`, or build-generated artifacts being copied?
5. **Check builder/cache:** did you switch builders, prune cache, run on a fresh CI runner, pass `--no-cache`, or fail to import external cache?
6. **Check base image and platform:** was `--pull` enabled, did the digest change, did CPU architecture, Dockerfile syntax/frontend, or platform dependencies change?
7. **Check cache mounts:** if `RUN` must rerun, is the package manager using the cache directory with the right permissions and path?

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Editing a JS file reruns `npm ci` | `COPY . .` placed before install step | COPY manifests/lockfile before RUN; COPY code afterward |
| Adding a host log triggers recompile | `COPY . .` includes log files | Update `.dockerignore` or copy selectively |
| Docker reports missing `package-lock.json` | File not created, wrong context, or ignored | Use right build context, commit lockfile, fix ignore rules |
| `npm ci` reports out-of-sync lockfile | `package.json` and `package-lock.json` diverged | Update lockfile via package manager and commit |
| Local build fast, CI always reinstalls | Fresh runner/cache on every job | Configure CI-appropriate external cache |
| Cache mount present yet `npm ci` still runs | Cache mount does **not** replace instruction cache | Check why COPY/RUN invalidated; cache mount only helps package downloads |
| npm redownloads packages despite cache mount | Different cache dir/user, GC'd cache, changed builder, or registry config | Check cache path/permissions, builder, network, and cache retention |
| Changed dependency yet build stays `CACHED` | Lockfile/manifests do not reflect change or step doesn't depend on actual file | Verify Dockerfile inputs and how dependencies are updated |
| Build uses old packages despite newer registry release | Valid cache and/or lockfile pins old version | Update lockfile/base image per workflow and rebuild deliberately |
| Image is small yet builds remain slow | Heavy compile/test steps, unshared cache, or huge context | Measure each step, configure appropriate caching, optimize dependency graph |
| Build behaves wrong on ARM64 | Native dependencies/cache built for AMD64, or image lacks target platform | Build/test per platform and use proper multi-platform images |

### Reading Logs to Separate Valid Cache Misses from Unintended Ones

Suppose two builds encounter these events:

| Change | `COPY manifest + lock` | `RUN install` | `COPY src` | `RUN compile` |
| --- | --- | --- | --- | --- |
| No input changes | Cache hit | Cache hit | Cache hit | Cache hit |
| Edit `src/handler.js` | Cache hit | Cache hit | Cache miss | Cache miss |
| Edit `package-lock.json` | Cache miss | Cache miss | May rerun due to upstream layer dependency | May rerun |
| Change base image digest | May need recomputation | May rerun | May rerun | May rerun |

This table is a **reasoning model for a linear Dockerfile with existing cache**, not a rigid guarantee for every BuildKit build. Multi-stage builds and build-graph optimizations can reuse independent branches.

## 12. Evaluating Effectiveness: Measure Instead of Guessing

A Dockerfile change is beneficial when it reduces build duration **in common scenarios**, not merely when logs look tidy.

Design a measurement plan:

1. **First build with cold cache** on an identified builder; record time, outputs, and heavy steps.
2. **Rebuild with no file changes**; confirm cacheable steps hit.
3. **Change only one source file** and rebuild; verify the install step does not rerun.
4. **Make a valid lockfile-only change**; ensure the install step genuinely updates.
5. **Run the same scenarios in CI**; if runners are ephemeral, verify external cache imports/exports properly.
6. **Inspect the runtime image** for size, contents, user, secrets, and application behavior; build speed is not the sole criterion.

Suggested tools:

```bash
docker build --progress=plain -t cache-lab:1.0 .

# If supported by the active Buildx builder:
docker buildx du

# Inspect history of the built image:
docker image history cache-lab:1.0
```

`docker buildx du` shows builder cache disk usage (depending on version/driver), while `docker image history` shows image history. **Neither command proves the application runs properly**; smoke tests and functional checks remain necessary.

### Use `--no-cache` Carefully

```bash
docker build --no-cache --progress=plain -t cache-lab:1.0 .
```

`--no-cache` forces build steps to recompute instead of using normal instruction cache. It is useful for verifying clean-build capability or forcing re-execution, not as a daily build-speed optimization. Also distinguish bypassing instruction cache from cache mount state, local registry data, and base image updates (which may require `--pull` to check for a newer base).

In CI/CD, schedule dependency and base image updates per security policy rather than **keeping cache indefinitely** just to save a few minutes.

## 13. Things to Keep Correct When Optimizing

| Goal | Do right | Avoid |
| --- | --- | --- |
| **Fast builds** | Separate manifests/lockfile from source; place stable steps early | `COPY . .` before install when unnecessary |
| **Accurate cache** | Include all inputs affecting dependencies | Trying to hide input files from the cache key |
| **Reproducibility** | Commit lockfiles, use deterministic install commands, record image digests | Relying on floating versions or `latest` tags for critical releases |
| **Lean images** | Multi-stage builds, copy only needed artifacts/runtime dependencies | Shipping compilers and dev tools in runtime images unnecessarily |
| **Security** | Ignore sensitive files, use secret mounts, control remote cache access | Using `ARG` or `COPY` to embed tokens into layers |
| **Compatibility** | Build/test per OS/CPU, manage native dependencies | Reusing artifacts across mismatched platforms |
| **CI operations** | Import/export cache across runners when beneficial | Assuming fresh runners inherently retain prior machine caches |
| **Quality** | Measure build + test, update dependencies on schedule | Trading away security patches for a cache hit |

Lockfiles are essential yet do not guarantee full reproducibility alone: builds still depend on base images, registries, package managers, environments, build args, artifact sources, and dependency access methods. Version pinning must be paired with safe testing and update processes.

## 14. Self-Check Exercises

**Question 1.** Why does a Dockerfile with `COPY . .` before `RUN npm ci` usually cause dependency installation to rerun after every edit to `server.js`?

**Question 2.** Order the four steps `COPY . .`, `RUN npm ci`, `COPY package.json package-lock.json ./`, and `RUN npm run build` to improve dependency caching.

**Question 3.** A project updates `package-lock.json` without editing source code. Should the old `npm ci` layer be reused? Why?

**Question 4.** How do `RUN` step caching and the `/root/.npm` cache mount differ?

**Question 5.** Why should host `node_modules` be ignored when building a Linux image on a developer workstation?

**Question 6.** A Python project has `requirements.txt` and `src/app.py`. Write a `COPY`/`RUN` ordering so editing only `app.py` does not force reinstalling packages.

**Question 7.** A CI team uses fresh runners for every job. The Dockerfile is optimized, yet there are no cache hits across pipeline runs. What viable solutions exist?

**Question 8.** In a Node multi-stage build, when is `npm ci` with `devDependencies` needed, and when are only production dependencies needed?

**Question 9.** Why should `--no-cache` not be enabled by default for every build if the goal is speed? When is it still useful?

**Question 10.** An application uses private npm packages. Should you `COPY .npmrc` containing a token into the image to speed up package installation? What is a better approach?

**Question 11.** A monorepo has a root lockfile and two workspaces, `web` and `shared`. Is copying only the root lockfile before `npm ci` always sufficient?

**Question 12.** How can you verify experimentally that editing source code does not trigger reinstalling dependencies?

### Suggested Answers

1. `COPY . .` depends on the contents of many files; when source code changes, the `COPY` step result changes and downstream `RUN` steps no longer match the cache.
2. `COPY package.json package-lock.json ./` → `RUN npm ci` → `COPY . .` → `RUN npm run build` (along with setting up `WORKDIR` and the base image).
3. **No**, because the lockfile is the input specifying dependency versions; dependencies must be reinstalled according to the updated lockfile.
4. Instruction cache can skip `RUN` completely when inputs match; a cache mount stores downloaded/package data to assist **when `RUN` actually executes**.
5. Host `node_modules` can target the wrong OS/CPU, include unrelated artifacts or temporary files, bloat the context, and trigger unnecessary invalidations.
6. `COPY requirements.txt ./` → `RUN pip install -r requirements.txt` → `COPY src/ ./src/`, combined with a cache mount and pinned dependencies when appropriate.
7. Configure cache export/import (registry, CI backend, or an equivalent mechanism) to share results between runners while controlling access permissions.
8. The build stage needs `devDependencies` when compilers/bundlers reside there; the runtime stage generally needs only production dependencies and built artifacts.
9. `--no-cache` forfeits the benefit of reusing build steps; use it when verifying clean builds or when intentional re-execution is required.
10. Never embed tokens into layers. Use BuildKit `--secret`/secret mounts, ignore sensitive files, and restrict access permissions.
11. Not always sufficient; it also depends on each workspace's `package.json` and any files affecting resolution/installation.
12. Build with `--progress=plain`, edit a single code file, rebuild, and verify that copying manifests and running install hit the cache while copying/building code reruns.

## Official References

- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): layer ordering, cache mounts, build context, and external cache.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): how cache keys change with `COPY`, `ADD`, `RUN`, and secrets.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): options for storing and sharing cache across builders.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): syntax for `COPY`, `RUN --mount`, `ARG`, and multi-stage builds.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): structuring Dockerfiles, choosing base images, and image maintenance.
- [Docker Docs — Dockerfile .dockerignore](https://docs.docker.com/build/building/context/#dockerignore-files): excluding files from the build context.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): providing temporary credentials to build steps without copying them into images.
- [npm Docs — npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci): installing dependencies from a lockfile in automated/CI environments.

**Key takeaway:** make **dependency declaration files and lockfiles** the inputs to the dependency-installation step, and copy **frequently changing source code** afterward. When only code changes, Docker/BuildKit can reuse package installation results. When dependencies genuinely change, the cache must invalidate in the right place. Combining `.dockerignore`, cache mounts, multi-stage builds, and external cache optimizes builds from laptop to CI while preserving reproducibility and security.
