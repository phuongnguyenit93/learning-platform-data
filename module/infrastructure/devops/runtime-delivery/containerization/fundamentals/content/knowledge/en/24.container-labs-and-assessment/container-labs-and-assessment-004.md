# Comprehensive Hands-On Labs and Fundamental Competency Assessment

## Lab Measuring Cache Hits/Misses and Reducing Runtime Image Size

Building a container can take considerable time because it must download dependencies, compile source code, and create the image filesystem. BuildKit speeds up repeated builds by storing the results of each build step and reusing them when the step's inputs have not changed. At the same time, Docker multi-stage builds separate build toolchains and development dependencies from the application's runtime image. This lab measures cache hits and misses using BuildKit output, intentionally modifies inputs to observe cache invalidation, and compares a single-stage image with a slimmed-down runtime image.

The goal is not merely making an image smaller. Learners need to explain why a step is cached, why a source change does not necessarily require reinstalling dependencies, which data is retained in the runtime image, and whether size metrics reflect local storage or registry transfer size. Results must be recorded from actual lab runs; do not guess percentage savings or build durations without measuring them.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lab connects three aspects: build caching to speed up image creation, multi-stage builds to separate build environments from runtime, and measurement to verify whether changes truly improve the workflow.

### 1. Expected Outcomes

After this lab, learners will be able to:

- Explain cache hits and cache misses at the build-step level.
- Read BuildKit output with `plain` progress mode to identify reused steps.
- Order `COPY` and `RUN` instructions so source changes do not invalidate unrelated dependency caches.
- Distinguish layer cache from BuildKit cache mounts.
- Intentionally trigger cache misses by changing input content and using the `no-cache` option.
- Use multi-stage builds to exclude compilers, dev dependencies, and unnecessary source code from the runtime image.
- Measure image size using the Docker CLI and understand the limitations of each measurement.
- Verify that the runtime image runs properly, executes as a non-root user, and contains only required artifacts.

### 2. Preparing the Environment

Requirements:

- Docker Engine with BuildKit and Docker Buildx.
- A builder capable of building Linux images.
- A terminal with the Docker CLI; lab command examples use POSIX-style shell syntax.
- Node.js is needed only if generating `package-lock.json` on the host; Docker builds use the Node image.
- Registry connectivity to pull base images and npm packages on the first build.
- Sufficient disk space to store two comparison images and the build cache.

Check versions and builders:

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

BuildKit is typically enabled by default with Buildx. If no builder is selected or the desired driver is unavailable, you can create a dedicated builder:

~~~bash
docker buildx create --name cache-lab-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

The builder creation command only needs to run once for the lab environment. A builder using the `docker-container` driver runs BuildKit inside its own container and supports cache exporters such as `registry`. Do not recreate a fresh builder on every build if you want to measure preserved caches across runs.

### 3. Sample Project Structure

Create a small Node.js TypeScript project:

~~~text
cache-lab/
├── .dockerignore
├── Dockerfile
├── Dockerfile.baseline
├── package.json
├── package-lock.json
├── tsconfig.json
└── src/
    └── server.ts
~~~

`package.json`:

~~~json
{
  "name": "container-cache-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "build": "tsc -p tsconfig.json",
    "start": "node dist/server.js"
  },
  "dependencies": {
    "express": "^4.21.2"
  },
  "devDependencies": {
    "@types/express": "^4.17.21",
    "@types/node": "^22.10.0",
    "typescript": "^5.7.2"
  }
}
~~~

Generate the lockfile and commit it to the project:

~~~bash
npm install
~~~

For repeatable builds, use `npm ci` to install the exact dependencies locked in `package-lock.json`. Do not delete or omit the lockfile when measuring cache because dependency resolution results could otherwise vary over time.

`tsconfig.json`:

~~~json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "CommonJS",
    "moduleResolution": "Node",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "rootDir": "src",
    "outDir": "dist"
  },
  "include": ["src/**/*.ts"]
}
~~~

`src/server.ts`:

~~~typescript
import express from "express";

const app = express();
const port = Number(process.env.PORT || 3000);

app.get("/", (_request, response) => {
  response.send("Container cache lab");
});

app.get("/health", (_request, response) => {
  response.status(200).json({ status: "ok" });
});

app.listen(port, "0.0.0.0", () => {
  console.log("Listening on port " + port);
});
~~~

`.dockerignore`:

~~~text
node_modules
dist
.git
coverage
.buildx-cache
npm-debug.log
~~~

Do not include the host machine's `node_modules` in the build context. Native dependencies might be compiled for the host's OS/CPU and be incompatible with the Linux image or target architecture. Docker should install dependencies inside the build environment matching the image.

### 4. Creating a Single-Stage Baseline Dockerfile

The baseline intentionally retains both development dependencies and source code in the final image:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json ./
COPY src ./src
RUN npm run build

ENV NODE_ENV=production
EXPOSE 3000
CMD ["npm", "start"]
~~~

The baseline image can run the application, yet still contains the TypeScript compiler, type definitions, development dependencies, TypeScript source files, and build-time files. It serves as a comparison benchmark, not a recommended production configuration.

### 5. Designing the Multi-Stage Runtime Dockerfile

The optimized Dockerfile separates build dependencies, compilation, production dependencies, and runtime:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS build-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci

FROM build-deps AS build
COPY tsconfig.json ./
COPY src ./src
RUN npm run build

FROM node:22-bookworm-slim AS prod-deps
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci --omit=dev

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json ./
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

Each stage has a distinct responsibility:

| Stage | Contents | Included in Runtime Image? |
|---|---|---|
| `build-deps` | Node, npm, and all dependencies including `devDependencies` | No |
| `build` | TypeScript source, `tsconfig`, and `dist` output | Only `dist` directory copied |
| `prod-deps` | Production dependencies only | Only `node_modules` copied |
| `runtime` | Node runtime, production `node_modules`, `dist`, and `package.json` | Yes |

The runtime image receives neither the TypeScript compiler, type definitions, source code, nor the npm cache from the build stages. `COPY --from` transfers only selected artifacts into the final stage. `USER node` runs the process as a non-root user.

Both dependency stages share the `npm-cache` cache mount to reuse downloaded packages. The cache mount is builder cache data and is not copied into the final image filesystem. When `npm ci` must re-run due to a lockfile change, the cache mount can still reduce package download time.

This example uses the same `node:22-bookworm-slim` base image in both baseline and runtime so the comparison isolates the effect of removing dev dependencies and source code. You can experiment with a smaller base image or `distroless` once you have a stable baseline; in that case, verify libc, certificates, timezone data, native modules, and debugging capabilities.

### 6. BuildKit Caching Operates at the Build-Step Level

BuildKit models a build as a graph of vertices/steps. A step's result can be stored and reused when its relevant inputs have not changed. Inputs that commonly affect cache include:

- Dockerfile instruction content and arguments.
- Base image and digest of preceding stages.
- Files or directories handled by `COPY`/`ADD`.
- Build arguments used in the step.
- Results of preceding dependent steps.
- Mounts or secrets with specific caching semantics.

If BuildKit finds a matching result, progress output typically displays `CACHED`. If inputs change, that step and downstream dependent steps may need to re-execute.

Caching is not simply "Docker has built this project before." It is tied to the exact content and dependency chain of each step. A change early in the chain can invalidate caches for many downstream steps; a change near the end usually affects only a small portion.

### 7. Why `COPY` Ordering Affects Caching

A poorly optimized Dockerfile often copies all source files before installing dependencies:

~~~dockerfile
FROM node:22-bookworm-slim
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
~~~

When source code changes, the input checksum for `COPY . .` changes. The `COPY` step misses, so `npm ci` afterward may have to re-run even though `package.json` and `package-lock.json` did not change.

The optimized Dockerfile separates dependency manifests from source code:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json ./
COPY src ./src
RUN npm run build
~~~

When editing only files in `src`, the steps copying package manifests and running `npm ci` remain cached. Only the source copy and build steps re-run. When `package-lock.json` changes, the dependency installation step is invalidated and downstream dependent steps must re-run.

For `COPY`/`ADD`, Docker hashes file contents to determine cache validity. Changing only a file's `mtime` does not necessarily cause a cache miss. To test invalidation, modify the actual contents of relevant files rather than merely running `touch`.

### 8. Distinguishing Layer Cache from Cache Mounts

Both mechanisms speed up builds, yet store different types of data:

| Mechanism | What Is Stored? | When Reused? | Included in Runtime Image? |
|---|---|---|---|
| Instruction/layer cache | Filesystem results and metadata of a build step | When instruction and corresponding inputs match | Only if layer belongs to a stage carried into the final image |
| BuildKit cache mount | Temporary data for build tools to reuse, e.g., npm download cache | When the builder retains the cache mount and the mounted instruction re-executes | Not automatically |
| External build cache | Cache metadata and results exported to local/registry/remote backend | When subsequent builds import the matching cache | No |
| Image layer | Filesystem delta of an image | When pulling an image or creating a container | Yes, if part of final image |

Example:

~~~dockerfile
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci
~~~

If the `RUN` step is fully cached, `npm ci` does not run again. If the step suffers a cache miss, `npm ci` executes again but can read already-downloaded packages from the cache mount. The cache mount speeds up re-execution; it does not turn the step into a cache hit.

Do not copy the npm cache directory into the runtime image. When a cache mount is mounted at a path during a build stage, its contents are not committed into the layer as normal files.

### 9. Lab A — Initial Build and Observing Cache Misses

Run the first optimized build:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

On the first run, the builder usually has no cached results for the project. Steps that fetch base images, install dependencies, compile code, and construct the runtime image will execute. Output will show image pulls or `RUN` execution; `CACHED` will not appear for steps lacking matching prior results.

Record:

- Total build time.
- Steps with significant execution duration.
- Which steps downloaded dependencies.
- Which steps compiled source code.
- Size of the produced image.
- Builder and platform used.

Do not compare the first build time directly against subsequent runs if the first build also downloaded base images or dependencies over the network while subsequent runs used local cache. Clearly document initial network and cache conditions.

### 10. Lab B — Rebuilding Without Changing Inputs

Run the exact same command with the same builder:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

Observe the output. Steps with identical inputs should display `CACHED`. If some steps still run, check:

- Whether a different builder was used compared to the first run.
- Whether the Dockerfile or files in the build context changed.
- Whether base images or build arguments differed.
- Whether `--no-cache` was used before or after.
- Whether an external cache was imported.
- Whether cache was pruned or the BuildKit builder/container was recreated.

Mark each step:

| Step | First Run Result | Second Run Result | Notes |
|---|---|---|---|
| Pull base image | Fill from output | Fill from output | May not re-download if already cached locally |
| `COPY` package manifests | Fill from output | Fill from output | Can be `CACHED` if inputs are unchanged |
| `npm ci` | Fill from output | Fill from output | Depends on manifests and prior stage |
| `COPY` source | Fill from output | Fill from output | Depends on source contents |
| `npm run build` | Fill from output | Fill from output | Depends on source and dependencies |
| Create runtime stage | Fill from output | Fill from output | Depends on copied artifacts |

Do not assume every base image pull line must display `CACHED`. BuildKit may check base image metadata while still using content already present locally.

### 11. Lab C — Modifying Source to Trigger a Scoped Cache Miss

Modify the response string on the root route in `src/server.ts`, for example changing it to `Container cache lab version 2`. Save the file and rebuild:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:source-change \
  .
~~~

Expected results:

- Steps copying `package.json` and `package-lock.json` can remain `CACHED`.
- The build-dependency installation step can remain `CACHED`.
- The source-copy step experiences a cache miss.
- `npm run build` must re-run.
- The runtime stage copies the new `dist` and creates the new image tag.
- The production-dependency installation stage can remain cached if manifests and base image did not change.

This demonstrates why separating `COPY` of dependency manifests from `COPY` of source code makes builds efficient. If the Dockerfile used `COPY . .` before `npm ci`, changing source code would unnecessarily force `npm ci` to re-run.

Note: updating only `mtime` with `touch` is not a reliable way to force a cache miss on `COPY`. Modify the actual byte content of a copied file.

### 12. Lab D — Modifying the Lockfile to Observe Dependency Cache Misses

Intentionally change a dependency in `package.json`, then update `package-lock.json` using `npm install` on the host or your project's dependency management workflow. Rebuild:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:dependency-change \
  .
~~~

Because `package-lock.json` changed, the `COPY` manifest step and `npm ci` steps in `build-deps` and `prod-deps` will be invalidated. Downstream compile and runtime steps depending on those stages will also re-run.

If you edit `package.json` without updating the lockfile, `npm ci` will report that the lockfile is out of sync. In real projects, `package.json` and `package-lock.json` must be updated together and reviewed as a single dependency change.

### 13. Lab E — Forcing a Build Without Instruction Cache

To create a control build, use `--no-cache`:

~~~bash
docker buildx build \
  --no-cache \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:no-cache \
  .
~~~

`--no-cache` instructs BuildKit not to use the build cache for instructions in this build. It is useful for measuring cold-build cost or verifying reproducibility from scratch. It does not delete all builder cache data, nor does it necessarily force base images to be re-downloaded.

If you want to check for newer base images, use `--pull`:

~~~bash
docker buildx build --pull --progress=plain --load -f Dockerfile -t cache-lab:pull-base .
~~~

`--pull` and `--no-cache` serve two different purposes. `--pull` requests checking/updating base images; `--no-cache` bypasses instruction cache. Combine them only when you specifically want to measure a build against updated base images without instruction cache.

### 14. Reading `--progress=plain` Output

Use `--progress=plain` for logs that are easy to save and compare. Abbreviated output might look like:

~~~text
[build-deps 1/4] FROM node:22-bookworm-slim
[build-deps 2/4] WORKDIR /app
[build-deps 3/4] COPY package.json package-lock.json ./
[build-deps 4/4] RUN npm ci

[build 1/3] COPY tsconfig.json ./
[build 2/3] COPY src ./src
[build 3/3] RUN npm run build
~~~

On subsequent runs, some lines may carry the `CACHED` status. This is an illustrative format, not guaranteed verbatim output across every BuildKit version. Step numbering and display formatting may vary by Dockerfile frontend.

For a fair comparison:

1. Use the same builder.
2. Use the same platform.
3. Use the same commit and build arguments.
4. Keep base image state consistent.
5. Change only one type of input per experiment.
6. Save the full output of each build.
7. Record both `CACHED` steps and executed steps.

Do not merely count `CACHED` lines. One large dependency download step can outweigh many small `COPY` steps. Record the duration and role of each step to determine real impact.

### 15. Measuring Build Time

On Linux/macOS, you can use `time`:

~~~bash
time docker buildx build --progress=plain --load -f Dockerfile -t cache-lab:optimized .
~~~

On PowerShell:

~~~powershell
Measure-Command {
  docker buildx build --progress=plain --load -f Dockerfile -t cache-lab:optimized .
}
~~~

Measure multiple times and note clearly:

- Cold build: builder has no matching cache yet.
- Warm build: rebuild with unchanged inputs.
- Source change: only source code changed.
- Dependency change: lockfile changed.
- No-cache build: instruction cache bypassed.

Durations can fluctuate due to registry, DNS, network, CPU, disk, runner load, filesystem caches, and other host processes. Do not draw efficiency conclusions from a single timing run.

### 16. Lab F — Comparing Baseline and Runtime Image Sizes

Build baseline:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile.baseline \
  -t cache-lab:baseline \
  .
~~~

Build optimized:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

Both Dockerfiles use the same `node:22-bookworm-slim` base image to minimize confounding variables. The main difference is that the optimized runtime image takes only production dependencies and build outputs, while the baseline keeps dev dependencies and source code.

Inspect sizes:

~~~bash
docker image ls cache-lab
docker image inspect cache-lab:baseline --format '{{.Size}}'
docker image inspect cache-lab:optimized --format '{{.Size}}'
~~~

The `Size` field in `image inspect` returns byte counts according to how Docker Engine reports image size. Record actual measurements, converting to MiB by dividing by 1,048,576 if needed. Never substitute illustrative numbers for actual local results.

Record layers:

~~~bash
docker history --no-trunc cache-lab:baseline
docker history --no-trunc cache-lab:optimized
~~~

`docker history` helps inspect which layers/instructions contribute to the image. Some layers may show `0B` due to metadata or empty layers. Sizes shown in `history` do not always add up simply to reclaimable disk space because layers can be shared.

### 17. Distinguishing Local Size from Registry Transfer Size

Different size metrics do not necessarily report the same number:

| Metric | Meaning |
|---|---|
| `docker image ls` / `inspect Size` | Local image size per Docker Engine, generally reflecting unpacked layer data |
| `docker history` | Size breakdown by layer/instruction inside the image |
| Manifest descriptor size | Size of blobs/layers referenced in the registry manifest, usually compressed blob size |
| Actual disk usage | Depends on layer sharing, snapshotter, other images, container writable layers, and caches |
| Pull duration | Depends on transferred bytes, network, registry, layer cache, and unpacking |

Thus, a smaller local image is a good signal, yet does not automatically prove pull times shrink proportionally. When optimizing for distribution, measure manifest/layer sizes or observe bytes downloaded from the registry and pull duration in a comparable environment.

View overall Docker disk usage:

~~~bash
docker system df
docker system df -v
~~~

Shared layers can cause reclaimable space to differ from total image `Size`. Do not add the sizes of `baseline` and `optimized` and assume they represent two wholly independent copies on disk.

### 18. Verifying the Runtime Image Contains Only Required Components

Inspect image history:

~~~bash
docker history --no-trunc cache-lab:optimized
~~~

Inspect configuration:

~~~bash
docker image inspect cache-lab:optimized --format \
  'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

If the image includes a shell, inspect directories:

~~~bash
docker run --rm --entrypoint sh cache-lab:optimized -c 'find /app -maxdepth 2 -type d -print'
~~~

The command above relies on the image containing `sh` and `find`. For minimal images without a shell or inspection tools, use `docker create` and `docker cp` to extract artifacts for inspection, or create a separate debug stage. Do not add debugging tools to the runtime image solely for convenience if production does not need them.

Expected in the lab's runtime stage:

- `/app/dist` containing compiled JavaScript.
- `/app/node_modules` containing only production dependencies.
- `package.json` if the application needs metadata.
- No TypeScript `src`, `tsconfig`, or TypeScript compiler.
- No npm cache directory from the build stage.
- Process runs as user `node`.

### 19. Testing the Application After Slimming

Run the container:

~~~bash
docker run -d --name cache-lab-app -p 3000:3000 cache-lab:optimized
~~~

Call the health endpoint:

~~~bash
curl --fail http://localhost:3000/health
~~~

Expected output is JSON containing `status` `"ok"`. Verify the process user:

~~~bash
docker exec cache-lab-app id
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' cache-lab-app
~~~

Once done:

~~~bash
docker rm -f cache-lab-app
~~~

If the application fails to start, inspect logs and dependencies:

~~~bash
docker logs cache-lab-app
docker inspect cache-lab-app
~~~

A small runtime image missing certificates, timezone data, shared libraries, or runtime files is still a broken image. Size is one criterion; correctness and operability are mandatory prerequisites.

### 20. Techniques for Reducing Runtime Image Size

| Technique | Effect | Notes |
|---|---|---|
| Multi-stage build | Excludes compilers and build tools from final stage | Copy only needed runtime artifacts |
| Install production dependencies only | Excludes test frameworks, compilers, and type packages | Classify dependencies accurately |
| Choose an appropriate base image | Reduces base filesystem | Verify libc, certificates, and compatibility |
| `.dockerignore` | Shrinks build context and avoids copying unneeded files | Does not shrink final image if ignored files were never copied |
| Selective `COPY` | Avoids pulling source, caches, logs, and local files into image | Order instructions to preserve cache |
| Clean package manager cache | Avoids retaining cache in runtime layers | Perform in the same `RUN` if cache was created in that layer |
| Run non-root | Limits process privileges in container | Ensure proper ownership and permissions |
| Distroless or minimal runtime | Removes shells and unneeded tools | Harder to debug directly; requires a separate debug workflow |
| Static binaries when suitable | Reduces shared library dependencies | Weigh binary size and security/patching requirements |

For OS packages, combine update/install and package cache removal in the same `RUN` instruction so cache data is not committed into the layer. Debian example:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Install only truly required runtime packages. Never delete libraries or certificates needed by the application just to hit a smaller number.

### 21. Smaller Base Images and Distroless

After establishing measurements with the same base image, you can try replacing the runtime base with a smaller image. For each change, verify:

- Whether the runtime provides the exact version and ABI required by the application.
- Whether native binaries or native modules are compatible with `libc`.
- Whether CA certificates are present for HTTPS calls.
- Whether timezone data is needed by the application.
- Whether the user/group and writable directories already exist.
- Whether a shell, package manager, or diagnostic tools are present.
- Whether security patching and base image update workflows meet requirements.

A distroless image contains only the runtime and essential dependencies. It can reduce attack surface and size, yet lacks a standard shell and package manager. Use a distroless image matching your language/runtime, and check the entrypoint and non-root configuration per the chosen image's documentation. Do not copy a `node_modules` tree containing native binaries built for a different `libc` or architecture into a distroless runtime.

### 22. External Cache for Ephemeral CI Runners

A builder's local cache can vanish when a CI runner is destroyed. For pipelines running on ephemeral runners, cache can be exported and imported through a registry:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/cache-lab:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/cache-lab:buildcache,mode=max \
  --progress=plain \
  --push \
  -t registry.example.com/team/cache-lab:release \
  .
~~~

Subsequent builds use the same `--cache-from` to import cache. The registry cache reference is a separate cache artifact; the `release` tag is the published image. `mode=max` can store intermediate stage caches to improve reuse in multi-stage builds.

This example requires a builder/driver supporting the registry cache exporter and appropriate credentials. Do not grant broader push permissions than necessary to the cache repository. If multiple branches write to the same cache reference, define tag/cache scoping conventions to avoid overwrites or unexpected cache-hit drops.

External caching can increase registry storage usage and export/import duration. Measure its benefit against saved build time, apply cache retention policies, and never confuse cache artifacts with release images.

### 23. Analyzing Causes of Cache Misses

When a step unexpectedly misses the cache, check in order:

1. Was the same builder/driver used as in the previous build?
2. Did the Dockerfile instruction or build arguments change?
3. Did the contents of files in `COPY`/`ADD` change?
4. Did `package.json` or `package-lock.json` change?
5. Did the base image digest change, or was `--pull` used?
6. Did an earlier step miss, forcing downstream dependent steps to re-run?
7. Was `--no-cache` used, or did cache import/export settings change?
8. Was local or remote cache pruned, expired, or inaccessible?

Some `RUN` commands depend on external data and can produce different results over time even with identical command text. The build cache does not automatically detect changes on remote repositories or package servers. To update dependencies, update the lockfile or trigger intentional invalidation via a reproducible workflow; do not rely on caching to detect remote data changes.

### 24. Lab Results Recording Table

Fill in your measured values:

| Experiment | Observed Cache Hit/Miss | Duration | Image Size | Notes |
|---|---|---|---|---|
| Initial optimized build | Fill from output | Measure actual | Measure actual | Initial builder/cache state |
| Unchanged optimized build | Fill from output | Measure actual | Measure actual | Warm build |
| Source-only change | Fill from output | Measure actual | Measure actual | Did dependency stage stay cached? |
| Lockfile change | Fill from output | Measure actual | Measure actual | Dependency stage invalidated |
| Build with `--no-cache` | Instruction cache bypassed | Measure actual | Measure actual | Control build |
| Single-stage baseline | From baseline output | Measure actual | Measure actual | Includes dev dependencies/source |
| Optimized runtime | From optimized output | Measure actual | Measure actual | Runtime artifacts only |

Calculate the local image size reduction percentage:

~~~text
reduction_percent =
  (baseline_size - optimized_size) / baseline_size * 100
~~~

`baseline_size` and `optimized_size` must use the same units. If `baseline` is 0 or measurements are not of the same type, do not compute a ratio. State clearly whether figures are in bytes or MiB, and whether they reflect local uncompressed image size or compressed registry layer size.

### 25. Post-Lab Analysis Questions

1. On the second build, how many steps displayed `CACHED`? Which steps still ran and why?
2. When modifying only `src/server.ts`, why can `npm ci` remain cached?
3. When `package-lock.json` changes, which stages are affected?
4. Why is `touch` alone not a reliable way to trigger a `COPY` cache miss?
5. How does the `npm-cache` cache mount differ from the layer cache of `RUN npm ci`?
6. Which directories and packages were removed from the runtime image compared to the baseline?
7. Why does using the same base image for both images make the comparison easier to interpret?
8. Does `docker image inspect` `Size` accurately reflect bytes transferred over a registry?
9. When is external caching needed in ephemeral CI runners?
10. If switching to `distroless`, which runtime components must be re-verified?

### 26. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Second build still runs `npm ci` | Lockfile/context changed, different builder, or cache lost | Compare builders, input checksums, and progress output |
| Editing source triggers dependency reinstall | `COPY . .` appears before `npm ci` | Copy package manifests and install dependencies before copying source |
| Build reports `npm ci` out of sync with lockfile | `package.json` and `package-lock.json` diverged | Update lockfile with `npm install` and commit both |
| Runtime missing module | Runtime stage copied wrong `node_modules` or mixed up dev/prod | Use `prod-deps` stage and verify production dependencies |
| Image is small but app fails to run | Missing library, certificate, file, or ABI mismatch | Check logs, dynamic dependencies, and runtime filesystem |
| Local image size did not shrink matching layer history | Layer sharing or differing size calculations | Use `docker system df -v` and measure exact metrics |
| No cache hits in CI | Ephemeral runner does not import/export cache | Use external cache or persistent builders |
| Cache hit when dependencies need updating | Cache does not detect remote data changes | Update lockfile or perform intentional invalidation |

### 27. Completion Criteria

- [ ] Buildx builder confirmed and used consistently.
- [ ] Project includes `package-lock.json` tracked in source.
- [ ] Baseline and multi-stage Dockerfiles use equivalent base images.
- [ ] Progress output saved for initial build and repeated build.
- [ ] Source modified to observe scoped cache miss.
- [ ] Lockfile modified to observe dependency cache invalidation.
- [ ] Control build executed with `--no-cache`.
- [ ] Baseline and optimized images compared via `inspect`/`history`.
- [ ] Actual numbers, units, and measurement conditions recorded.
- [ ] Runtime image serves the `/health` endpoint.
- [ ] Process runs as a non-root user.
- [ ] Verified runtime image contains no unnecessary source code or dev dependencies.
- [ ] Distinguished local image size from layer transfer size over a registry.
- [ ] Explained cache mounts, instruction cache, and external cache.

This lab shows that BuildKit caching operates per build step and along step dependency chains. Separating package manifests from source code preserves dependency caching when only source code changes; changing the lockfile invalidates dependency steps; and `--no-cache` provides a control measurement. Multi-stage builds keep compilers, dev dependencies, and source code out of the runtime image by copying only production dependencies and compiled artifacts. Results must be verified via progress output, `docker inspect`, `docker history`, `docker system df`, and application testing, while clearly noting how local image size measurements differ from registry transfer sizes.
