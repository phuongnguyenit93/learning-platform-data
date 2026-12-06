# Identifying the Cause of a Cache Hit or Cache Miss

When building a Docker image multiple times, some steps are reused from a previous build and some steps must run again. A **cache hit** occurs when BuildKit or the builder finds a cached result matching a build step's inputs; a **cache miss** occurs when no matching result exists and the step must be executed again. Knowing exactly which step missed and why helps reduce build time, avoid unnecessary dependency downloads, and keep release processes stable.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners practice building, distributing, and running images while optimizing layers and filesystems. Build caching is an important part of that workflow: Dockerfile ordering, build context contents, base images, build arguments, and builder configuration all affect how well results can be reused.

## 1. How Does Caching Work During an Image Build?

A Dockerfile describes a sequence of operations to create an image. Each instruction can produce a new filesystem state or configuration. When rebuilding, the builder checks whether each step's result can be reused. If the current step's cache key matches an existing cached result, the builder reuses that result without re-executing the corresponding operation.

With BuildKit, the build process is represented as a graph of operations (an LLB graph). Each operation has its own inputs and dependencies. When an input changes, only the operations depending on that input need to be recomputed; independent branches can still use the cache. The phrasing "each line of a Dockerfile is a layer" is helpful at an introductory level, but it does not fully describe all BuildKit operations, especially with mounts, stages, and build graphs.

```mermaid
flowchart TD
    A[Read Dockerfile and build context] --> B[Generate build operations and cache keys]
    B --> C{Matching cached result?}
    C -->|Yes: cache hit| D[Reuse result]
    C -->|No: cache miss| E[Execute operation]
    E --> F[Store result in build cache]
    D --> G[Proceed to next dependent operation]
    F --> G
    G --> H[Finalize image]
```

Build caching is a time-saving optimization. It does not change the intended semantics of the Dockerfile: if the cache is deleted, another builder is used, or the build runs on a new machine, the image must still be reproducible from its declared inputs.

## 2. Where Are Cache Hits and Cache Misses Visible?

When using BuildKit through Buildx, you can enable readable logs with:

```bash
docker buildx build --progress=plain -t demo-app:dev .
```

In the output, a reused step typically shows the `CACHED` status:

```text
 => CACHED [build 2/5] WORKDIR /src
 => CACHED [build 3/5] COPY package*.json ./
 => [build 4/5] RUN npm ci
 => [build 5/5] COPY . .
```

Steps without `CACHED` are being executed in this build. If using the classic builder or an older CLI version, the message may read `Using cache`. Log formatting varies by builder and version, but the principle remains identifying which operations are reused and which rerun.

Do not judge whether caching worked solely by looking at total build time. A `RUN` step can execute very quickly, while `CACHED` steps can still appear in an overall slow build if pulling base images, fetching remote cache from a registry, exporting the image, or pushing to a registry takes a long time.

### 2.1. Reading from the First Missed Step

When a Dockerfile has multiple sequential dependent steps, a change in an early step can invalidate the cache for many subsequent steps. Therefore, find **the first step** that no longer shows `CACHED`, and then inspect that step's inputs and parent state.

Example:

```text
 => CACHED [1/6] FROM python:3.12-slim
 => CACHED [2/6] WORKDIR /app
 => CACHED [3/6] COPY requirements.txt .
 => [4/6] RUN pip install -r requirements.txt
 => [5/6] COPY src/ ./src/
 => [6/6] CMD ["python", "-m", "app"]
```

If `RUN pip install` misses, `COPY src` and subsequent dependent steps may also need to rerun because their input state has changed. This does not mean every step in the entire build graph loses cache; independent branches can continue to be reused.

## 3. What Factors Determine a Cache Key?

A cache key is an identifier used to match a build operation against stored results. How keys are generated depends on the operation type and builder. Important factors typically include:

- The build instruction or operation and its arguments.
- Input state from the preceding step, including filesystem and relevant metadata.
- Contents or metadata of files used by `COPY`, `ADD`, and certain input mounts.
- Build argument or environment values used in the operation.
- The base image and the state of any referenced stage.
- Mount configurations, secret IDs, and related options per BuildKit's cache rules.

There is no single cache key string always printed in logs. A useful diagnostic approach is to identify what kind of inputs an operation consumes and then check which input changed since the previous build.

### 3.1. `COPY` and `ADD`: Source File Changes

For `COPY` and `ADD`, Docker computes a checksum from the source files used in the operation. If contents or relevant metadata change, the operation's cache may miss. Merely changing a file's `mtime` is not used to trigger cache invalidation for `COPY`/`ADD` under current Docker rules.

Example:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
```

If only a file in `src/` is edited, `COPY package*.json` and `RUN npm ci` can continue to hit cache; `COPY src/` will miss. This is why dependency manifests should be separated from frequently changing source code.

A file in the build context that is not used by the Dockerfile usually does not invalidate every build step. However, if files are copied using a broad pattern such as `COPY . .`, changing that file can cause the `COPY` operation to miss cache. Files excluded by `.dockerignore` are not sent as standard build context inputs.

### 3.2. `RUN`: Identical Commands Do Not Guarantee External State

For a normal `RUN`, Docker matches the command and the operation's input state. Docker does not automatically check whether the contents of a package repository, URL, or external service have changed since the previous build.

Example:

```dockerfile
RUN apt-get update
RUN apt-get install -y curl
```

If the Dockerfile and input state have not changed, `RUN apt-get update` can hit cache even if the repository has newer package versions. The cache reflects the result of the previous run, not the latest state of the Internet.

To update the package index and install packages in the same operation, it is common to write:

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

Combining the commands avoids reusing a stale package index while running an install step separately. However, if the entire `RUN` operation still hits cache, the command will not run again. When an intentional update is needed, use an appropriate cache-busting strategy or `--no-cache`.

### 3.3. `ARG` and `ENV`

`ARG` can pass values into the build process. When an `ARG` value is used in an operation, changing its value can cause that operation and dependent steps to miss cache. In a Dockerfile, declaring `ARG` by itself does not necessarily invalidate cache immediately; the effect begins where the value is used according to builder rules.

Example:

```dockerfile
ARG APP_VERSION=1.0
RUN echo "Building version ${APP_VERSION}" > /app-version.txt
```

First build:

```bash
docker build --build-arg APP_VERSION=1.0 -t demo-app:1.0 .
```

Build with a different value:

```bash
docker build --build-arg APP_VERSION=1.1 -t demo-app:1.1 .
```

Changing `APP_VERSION` requires recomputing the operation that uses the `ARG`. If an `ARG` is used in `FROM`, it can change the stage's base image and affect subsequent operations in that stage.

`ENV` is environment configuration written into the image. Changing an `ENV` instruction can alter configuration and the input state for later operations. Do not use `ARG` or `ENV` to pass sensitive secrets; use BuildKit secret mounts.

### 3.4. `FROM` and Base Images

The base image is a critical input. A tag like `python:3.12-slim` can be updated to point to a new digest. If the build continues using the same digest, cache based on that base image can be reused. If the tag resolves to a new digest, the base state changes and dependent steps can miss.

Two options are often confused:

- `--pull`: requests checking and pulling a newer version of the referenced base image, if available.
- `--no-cache`: disables reusing cache for build steps.

`--pull` does not mean invalidating the entire cache. If the checked base image still has the same digest and other inputs have not changed, eligible steps can still hit cache. Conversely, `--no-cache` does not ensure a base image tag is up to date; use `--pull` when the goal is to check for a new base image.

## 4. Why Cache Misses Cascade to Subsequent Steps

A build step receives its input state from preceding dependent steps. When an operation produces a new state, the cache key of the next operation can change because its input is now different. Consequently, a cache miss early in the chain typically causes misses in later steps.

Example of an unoptimized Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
CMD ["node", "dist/server.js"]
```

Because `COPY . .` precedes dependency installation, modifying a source or documentation file can cause the `COPY` step to miss and force `npm ci` to rerun.

It can be reordered:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build

CMD ["node", "dist/server.js"]
```

When only source is edited, copying dependency manifests and `npm ci` can be reused. Copying source and building the application will rerun. This ordering places infrequently changing inputs earlier and frequently changing inputs later.

It is not always better to split every command into many layers. The goal is to separate by logical groups of inputs and dependencies, balancing cache reusability, image size, readability, and maintainability.

## 5. How Build Context and `.dockerignore` Affect Caching

The build context is the set of files sent to the builder for use during the build. With the command:

```bash
docker buildx build -t demo-app:dev .
```

the `.` specifies the context directory. A Dockerfile may use only part of the context via `COPY` or `ADD`, but if it uses `COPY . .`, many files in the context become inputs to that operation.

`.dockerignore` excludes unnecessary files from the standard context. Example:

```text
.git
node_modules
dist
coverage
*.log
.env
```

This reduces data sent to the builder, avoids putting unneeded files into the image, and limits unrelated changes from invalidating broad `COPY` operations.

Do not exclude configuration files or lockfiles that the build actually needs. If `.dockerignore` excludes `package-lock.json`, `COPY package*.json ./` may no longer receive the expected input and the build may fail.

With named build contexts or `COPY --from`, check the exact referenced source. A change in a source stage can cause the `COPY` from that stage and its dependent steps to miss, while independent stages can still use the cache.

## 6. Cache Mounts and Secret Mounts in BuildKit

BuildKit provides mount types for `RUN` operations. Their behavior differs from creating standard filesystem layers.

### 6.1. Cache Mounts

`RUN --mount=type=cache` creates a cache storage area that can be reused across build executions. Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY src/ ./src/
RUN npm run build
```

A cache mount can keep npm's downloaded data so that when the next `npm ci` has to execute, it does not need to re-download all packages. However, a cache mount is not an application data layer packaged into the image. Mount contents can be cleaned up by the builder and must not be treated as persistent data storage.

If the `RUN` operation itself gets a cache hit, the command does not rerun; a cache mount does not force the command to execute just to check for new contents. Cache mounts primarily speed up an operation when it needs to run.

### 6.2. Secret Mounts

BuildKit secret mounts allow supplying secrets during build time without writing them into image layers via `ARG` or `ENV`:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
```

The secret can be passed at build time:

```bash
docker buildx build \
  --secret id=npmrc,src=$HOME/.npmrc \
  -t private-app:dev .
```

Secret contents are not used as a cache key in a way that automatically invalidates cache when the secret changes. If the secret changes while the build operation still gets a cache hit, the command may not rerun with the new secret. If you need to force the operation to rerun after changing credentials, use a non-sensitive cache-busting input or disable cache for that build; do not pass secret values in an `ARG` as a cache buster.

## 7. Local Cache, Different Builders, and Remote Cache

Cache may reside inside the active builder. If you switch to a different builder, a fresh CI machine, or a new build environment, the local cache may not exist. As a result, builds miss even when the Dockerfile and source have not changed.

BuildKit supports importing and exporting cache to share results across builds. Example with registry cache:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:latest \
  --push .
```

`--cache-from` imports previously exported cache; `--cache-to` exports the cache results of the current build. `mode=max` requests exporting more cache records, which is useful with multi-stage builds when you want to reuse intermediate stages as well. Check whether the cache exporter type and registry are supported by your builder.

Remote caching lets fresh CI runners reuse results from earlier builds. However, caches must be managed by branch, environment, and appropriate access permissions. Do not let an untrusted branch's cache overwrite the cache used by a trusted release pipeline.

## 8. Workflow for Identifying the Cause of a Cache Hit or Miss

When a build is unexpectedly slow or a step repeatedly reruns, follow this sequence.

### Step 1: Confirm the Builder and Build Command

Record the build command, active builder, build context, Dockerfile, build arguments, target stage, and cache options. With Buildx, inspect builders:

```bash
docker buildx ls
docker buildx inspect
```

If the previous run used a different builder, machine, or CI runner, the local cache may not be shared.

### Step 2: Display Detailed Logs

```bash
docker buildx build --progress=plain -t demo-app:debug .
```

Note the first step that does not show `CACHED`. Do not look only at the final step; later steps may miss because they depend on an input state that changed earlier.

### Step 3: Identify the Input Types of the Missed Step

Check the step against these questions:

- Did the Dockerfile instruction or its arguments change?
- Was a file used by `COPY` or `ADD` modified, added, deleted, or did its relevant metadata change?
- Is that file in the build context and not excluded by `.dockerignore`?
- Is an `ARG`/`ENV` used in the step whose value just changed?
- Did the base image resolve to a new digest?
- Did a referenced source stage, mount, or build context change?
- Does the builder have a matching local or remote cache available?

### Step 4: Inspect File and Context Changes

View diffs in version control:

```bash
git status --short
git diff -- Dockerfile .dockerignore package.json package-lock.json
```

Check the files that the `COPY` operation actually consumes. A file modified in the repository that is not used by the operation may not affect that operation's cache. Conversely, `COPY . .` can cause unrelated documentation or log file changes to miss cache.

### Step 5: Compare Builds With and Without Cache

To determine actual execution time and see if commands succeed without cache:

```bash
docker buildx build --no-cache --progress=plain -t demo-app:no-cache .
```

`--no-cache` is a diagnostic test and can make builds significantly slower. Do not use it by default in pipelines unless specifically required.

If you suspect the base image changed, try:

```bash
docker buildx build --pull --progress=plain -t demo-app:pull-check .
```

Compare the result with a normal build to see whether the cache miss came from a base image change or another input. `--pull` and `--no-cache` can be combined when you need both to update the base image and force steps to re-execute.

### Step 6: Adjust Dockerfile Structure or Cache Configuration

After identifying the cause, apply an appropriate fix:

- Separate dependency manifests from source code so source changes do not reinstall dependencies.
- Scope `COPY` to only the required files or directories.
- Add `.dockerignore` entries for unrelated files.
- Place infrequently changing steps earlier and frequently changing steps later.
- Use cache mounts for package managers or compilers when operations must rerun.
- Configure remote cache for fresh CI runners.
- Use intentional cache busting when external data must be refreshed.

## 9. Common Cache Hit/Miss Scenarios

| Scenario | Typical Result | Cause |
|---|---|---|
| No changes to Dockerfile or build inputs | Many steps hit cache | Cache keys and input states still match |
| Only source copied in a later step is edited | Earlier dependency steps hit; source `COPY`/build miss | Input to the later step changed |
| Lockfile copied before package install is edited | `COPY` lockfile and dependent steps miss | Input file contents changed |
| Unrelated file edited while using `COPY . .` | `COPY` and subsequent steps may miss | File belongs to the broad `COPY` operation's inputs |
| File excluded by `.dockerignore` is edited | Usually does not affect standard `COPY` operations | File is not in the used context |
| Rerunning `RUN apt-get update` with identical command | May hit cache | Docker does not automatically check external repository state |
| Changing an `ARG` value used in `RUN` | Step using `ARG` and dependent steps may miss | Input value to the operation changed |
| Base image tag updated to a new digest | Steps depending on base image may miss | Base state changed |
| Switching to a fresh builder without cache import | Many steps miss | Local cache is absent on the new builder |
| Importing compatible remote cache | Can hit cache on a fresh CI runner | Builder finds exported cache records |
| Secret content changes | Does not automatically cause a cache miss solely due to secret content | Secret content is not used as a cache key |
| Cache mount content changes | Does not automatically invalidate layer cache | Cache mount is auxiliary storage, not output layer content |

## 10. Misconceptions to Avoid

**Assuming `CACHED` means external data is up to date.** Cache proves the builder has a result matching tracked inputs; it does not prove a package repository or external URL has not changed.

**Assuming a single cache miss invalidates the entire cache.** Usually only the missed operation and its dependent operations need recomputing. Independent branches can still be reused.

**Assuming `--pull` and `--no-cache` are the same.** `--pull` checks the base image; `--no-cache` disables using cache for build steps.

**Assuming cache mounts always cause layer cache misses.** Cache mounts can preserve downloaded data between command executions, but by themselves they do not force a `RUN` command to rerun.

**Assuming changing a secret automatically triggers a rebuild.** Secret contents do not automatically invalidate cache; use a non-secret cache-busting input if you actually need the operation to rerun.

**Assuming every file in a repository affects the cache.** Only files that become inputs to a build operation affect that operation's cache key; `.dockerignore` and `COPY` scope matter greatly.

## 11. Practice: Finding the Step That Breaks Cache

Create a test directory with the following files:

```text
cache-lab/
├── Dockerfile
├── package.json
├── package-lock.json
└── src/
    └── index.js
```

Sample Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN node --check src/index.js

CMD ["node", "src/index.js"]
```

First build:

```bash
docker buildx build --progress=plain -t cache-lab:1 .
```

Rebuild without editing any files:

```bash
docker buildx build --progress=plain -t cache-lab:2 .
```

Observe the steps marked `CACHED`. Next, edit only `src/index.js` and rebuild. Copying dependencies and `npm ci` can still hit cache, while copying source and running the syntax check will rerun.

Finally, edit `package-lock.json` and rebuild. Copying the lockfile and `npm ci` will need to be recomputed; subsequent steps that depend on the new dependency output may also miss.

Try adding a `notes.txt` file and observe. Because the Dockerfile does not use `COPY . .` and instead copies two specific input groups, the notes file is not used by those `COPY` operations and typically does not invalidate their cache.

## 12. Key Takeaways

- A cache hit reuses a build operation's result when the cache key and inputs match; a cache miss requires re-executing the operation.
- Read `--progress=plain` logs and locate the first missed step to trace the root cause.
- `COPY`/`ADD` depend on source file contents and relevant metadata; changing `mtime` alone does not cause cache invalidation under current Docker rules.
- Standard `RUN` instructions do not automatically check the latest state of external repositories or services.
- Changing used `ARG` values, base images, build contexts, stages, or input state can cause cache misses.
- A cache miss in an earlier step can cause subsequent dependent steps to miss; independent branches can still hit.
- Order dependency manifests before source code and narrow `COPY` scopes to keep stable steps cached.
- `.dockerignore` shrinks the context and excludes unnecessary files from build inputs.
- Cache mounts speed up commands when they execute; remote caches share cache across builders and CI runners.
- `--pull` checks for a newer base image; `--no-cache` forces build steps not to reuse cache.
- Secret contents do not automatically cause cache misses; use a non-sensitive cache-busting input when you need an operation to rerun.

By reading the first cache-missed step and identifying which input changed, operators can adjust the Dockerfile, build context, or builder configuration to increase cache hit rates while keeping build outputs reproducible.
