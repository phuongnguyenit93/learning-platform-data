# Distinguishing Cache Data from Actual Build Outputs

## Learning Objectives

After this lesson, you will be able to:

- Explain that **BuildKit** uses cache to accelerate builds, while only an **exporter** delivers results to consumers such as Docker Engine, a registry, or an artifact directory.
- Distinguish step build cache, **cache mounts**, imported/exported external cache, and published **OCI/Docker images**.
- Explain the common difference between Buildx builders using the `docker` driver vs. `docker-container` driver: a build completes yet `docker image ls` still shows no image.
- Choose `--load`, `--push`, or `--output` to deliver results to local Docker Engine, a registry, an OCI archive, or a host directory.
- Use `--cache-from`, `--cache-to`, `docker buildx du`, and image inspection commands to observe each storage area accurately.
- Run a hands-on lab demonstrating cache-only builds, `--load` builds, and artifact exports without mistaking cache data for deployable releases.
- Diagnose cache, builder, registry permission, platform, and image lifecycle issues in CI/CD.

## 1. The Problem: Build Reports Success, Yet No Image Appears

Consider this situation:

~~~bash
docker buildx build --builder my-builder -t web:1.0 .
docker image ls web
~~~

The builder reports a successful build, yet the second command shows no `web:1.0` image. Learners often assume the build failed or the cache is corrupted. However, if `my-builder` uses the **`docker-container` driver** without a selected output, the build result can **remain solely in the builder's cache**. The Docker Engine queried by `docker image ls` does not automatically receive the image.

Conversely, with the default builder using the `docker` driver, standard `docker build` or `docker buildx build` usually places the result into the Docker Engine image store automatically. The difference lies in the **builder driver and exporter selection**, not whether the image tag was formatted correctly.

Three separate questions must be asked:

1. **Did the build succeed?** Did the builder resolve the operation graph and produce the required snapshots/cache records?
2. **Where was the artifact exported?** Local image store, registry, tar/OCI archive, host directory, or no output?
3. **Is the artifact usable at the deployment target?** Can local `docker run`, production nodes, registry consumers, or release pipelines see the right image/digest?

In this lesson, **"cache"** means data the builder can reuse across steps; **"build output"** means the product exported via an exporter to a requested destination. Both may share underlying layer blobs, yet they differ in purpose, metadata, location, and lifecycle.

## 2. BuildKit, Buildx, Builder Drivers, and Exporters: What Each Does

**BuildKit** is the build execution engine. With Dockerfiles, the frontend translates instructions into an operation graph for BuildKit to solve. The builder locates reusable cached results, runs necessary steps, and produces the corresponding filesystem/config result.

**Buildx** is the Docker CLI interface for creating/selecting builders, invoking BuildKit, and configuring platforms, cache import/export, and export destinations. A build may span multiple stages; what gets produced depends on the target stage and exporter, not merely a tag.

~~~mermaid
flowchart LR
    A["Dockerfile + build context"] --> B["Buildx CLI / Dockerfile frontend"]
    B --> C["BuildKit builder / solver"]
    K1["Internal cache<br/>snapshots, records, content"] <--> C
    K2["External cache<br/>registry/local/gha..."] <--> C
    C --> E{"Selected exporter?"}
    E -->|"--load / docker exporter"| D["Docker Engine image store"]
    E -->|"--push / registry exporter"| R["OCI Registry"]
    E -->|"--output type=local / tar"| F["Artifact directory or file"]
    E -->|"No image export on matching driver"| K1
~~~

**Diagram note:** BuildKit can execute cache and export operations across relevant steps without physically copying every object from a single store. The diagram illustrates **logical destinations** to prevent confusing "the cache already has layers" with "the image is present in the daemon/registry."

### Frequently Confused Terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Builder instance** | Buildx environment executing the build. | Builder `bk-output-lab`, `docker-container` driver. |
| **BuildKit cache record** | Reusable result for an operation given equivalent inputs. | Cache hit on `RUN npm ci`. |
| **Cache mount** | Mutable directory used inside a `RUN` step to reuse tool data. | `RUN --mount=type=cache,target=/root/.npm`. |
| **External cache** | Cache data persisted in a backend for other builders to import. | `--cache-to type=registry,...`. |
| **Image result** | Filesystem layers and config ready to be exported as an image/manifest. | Output of the Dockerfile's final stage. |
| **Docker Engine image store** | Image repository read by `docker image ls` and `docker run` on that daemon. | Local image `web:1.0` after `--load`. |
| **Registry image** | Manifest/index, image config, and blobs served by a registry by tag/digest. | `registry.example.org/team/web:1.0` after `--push`. |
| **Artifact exporter** | Mechanism writing filesystem/tar/OCI archives to another destination. | `--output type=local,dest=./out`. |

**A tag** such as `web:1.0` is an intended name for an image result. **Passing `-t` alone does not guarantee the image was loaded or pushed.**

## 3. What Does BuildKit Cache Hold, and What Does It Not?

A builder stores filesystem snapshots, metadata, and records identifying results of past operations. Internal cache enables fast rebuilds without repeating package downloads or compilation.

Example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work
COPY deps.txt ./deps.txt
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt
COPY app.txt ./app.txt
RUN cat deps-result.txt app.txt > result.txt
CMD ["cat", "/work/result.txt"]
~~~

If only `app.txt` changes, the builder can still reuse cache for processing `deps.txt`; downstream steps dependent on the changed file update. **That is cache efficiency**, which does not decide whether an image gets exported.

An easy distinction to remember:

- **Cache hit**: "I computed this step with equivalent inputs and can reuse the result."
- **Export image**: "I packaged the deployable result and wrote it to the requested image store/registry."
- **Push image**: "The registry received and stored the manifests/config/layers for the pushed reference."
- **Load image**: "The target Docker Engine imported the result into its local image store for `docker image ls/run`."

### Cache Is Not a Named Runnable Image

Even if BuildKit snapshots hold all data from prior steps, **never assume** a local image tag or registry manifest automatically exists. Verify availability solely at the **actual export destination**. Cache can be garbage-collected, pruned independently, or reside on a different builder than the one another Docker command queries.

Conversely, an image already loaded into Docker Engine can persist even after BuildKit cache records are pruned. Image stores and build caches have separate references and lifecycles.

## 4. Three Distinct Cache Types: Step Cache, Cache Mounts, External Cache

### 4.1. Step Result Cache

When rebuilding the same Dockerfile/context:

~~~bash
docker buildx build --progress=plain -t demo:1.0 .
~~~

If the builder and cache inputs match, BuildKit logs can report `CACHED` for already-computed steps. This is internal build-graph cache. It does not guarantee the cache lasts forever or exists on another CI runner.

### 4.2. Cache Mounts Used During RUN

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

Cache mounts let npm reuse previously fetched packages even when the install step must re-run. This is **builder-managed mutable data**, not a directory automatically committed into the runtime image filesystem.

Specifically, a cache mount is neither a Docker volume attached to runtime containers nor a guaranteed `/root/.npm` directory inside the final image. Know that the mount exists during the **build-time `RUN` step**, not inside running containers.

### 4.3. External Cache Shared Across Builders

Buildx can import/export cache via supported backends:

~~~bash
# ILLUSTRATIVE TEMPLATE: substitute real registry, credentials, and image name
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/demo:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/demo:buildcache,mode=max \
  --tag registry.example.org/team/demo:1.0 \
  --push \
  .
~~~

Here:

- `--cache-from` **imports data to improve build step reuse**.
- `--cache-to` **exports cache** to a separate registry reference.
- `--tag ...:1.0 --push` **exports the production image** to the registry.
- The cache reference and image reference **serve different purposes**, even though both can share layer blobs inside the same registry storage.

**Important:** A cache reference is not automatically a valid runnable release image. Never configure Kubernetes or Compose to deploy `:buildcache` as an application image simply because the registry displays a manifest at that tag.

## 5. How Does the Builder Driver Determine Default Output?

Buildx supports multiple drivers, with two common ones:

| Driver | Where BuildKit runs | Common default output behavior |
| --- | --- | --- |
| `docker` | BuildKit attached to the selected Docker Engine. | Normal Docker build flows **load results into the local image store**. |
| `docker-container` | BuildKit running in a Docker-managed container. | Without configured output, **builds may retain results solely in cache**; specify `--load`/`--push`/`--output` or appropriate driver defaults. |
| `remote` | BuildKit daemon at a remote endpoint. | Depends on exporter and builder configuration; local Docker Engine does not automatically have the image. |
| `kubernetes` | Builder running on supported Kubernetes infrastructure. | Requires explicit output and appropriate registry/daemon connectivity. |

In supporting Buildx versions, a `docker-container` builder can be created with `default-load=true` to alter default loading behavior. Thus claiming "`docker-container` **always** keeps cache only" is inaccurate when ignoring options and versions.

Inspect directly:

~~~bash
docker buildx ls
docker buildx inspect
~~~

`docker buildx ls` lists builders, drivers, statuses, and supported platforms. `docker buildx inspect` shows details of the current builder; for a named builder, run `docker buildx inspect BUILDER_NAME --bootstrap` to start and inspect the daemon. The selected builder is not necessarily the default builder used by `docker build` on another Engine.

### Distinguishing Docker Context vs. Buildx Builder

- **Docker context** determines which Docker Engine/API general CLI commands target.
- **Buildx builder** determines which **BuildKit instance** runs the build.
- **Exporter** determines **where output goes**.

If you run Buildx with a remote/container builder, do not assume `docker image ls` on the current context already holds the image. Identify both the **builder** and the **output target** before inspecting.

## 6. `--load`: Loading an Image into Docker Engine

With `docker buildx build`, `--load` is shorthand for the **Docker image exporter**, typically used to load a single-platform result into the Docker Engine image store connected to Docker CLI/Buildx.

~~~bash
docker buildx build \
  --builder my-builder \
  --platform linux/amd64 \
  --tag web:1.0 \
  --load \
  .
~~~

After building, on the **exact Docker Engine receiving the output**:

~~~bash
docker image ls web
docker image inspect web:1.0
docker run --rm web:1.0
~~~

`web:1.0` and `my-builder` are placeholders. `docker run` only succeeds if the image has a runnable command/entrypoint for that platform/runtime.

**Multi-platform limitation:** Docker exporter behavior and multi-platform loading depend on the Engine's image store and version. On classic image stores, a single `--load` usually supports only **one platform**; to publish a multi-platform image index, `--push` to a supporting registry is standard. Docker Engines with the containerd image store support multi-platform images differently, though you should never claim every environment behaves identically.

### Why `--load` Does Not Mean "Deployed"

Loading into a local image store makes the image visible only to **that daemon**. It does not create containers, restart running services, or distribute the image to other nodes. Deployment still requires `docker run`, Compose recreation, or an orchestration rollout.

## 7. `--push`: Exporting Images to a Registry Without Local Load

~~~bash
# TEMPLATE: requires real registry, push credentials, and compatible image
docker buildx build \
  --builder my-builder \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

With a builder having the necessary platforms/workers/emulation, Buildx exports image variants and an **image index/manifest list** to the registry. Once successful, authorized systems elsewhere can pull by repository/tag or digest.

**`--push` does not automatically load pushed images into `docker image ls` on your laptop.** To inspect pushed results, use registry-aware tooling:

~~~bash
docker buildx imagetools inspect registry.example.org/team/web:1.0
~~~

This is a template against a fictional registry; if nothing was pushed, nothing exists to inspect there. To verify payloads, check digests, platform manifests, and signing/scanning policies. Never rely on `docker image ls` alone as proof an image published cleanly.

### Two Checks for Two Locations

| What you want to verify | Where to check | Typical command |
| --- | --- | --- |
| Loaded locally? | Docker Engine image store. | `docker image ls`, `docker image inspect IMAGE`. |
| Pushed to registry? | Registry. | `docker buildx imagetools inspect REPO:TAG`, trusted registry API/UI. |
| Used by a container? | Target Docker daemon. | `docker container inspect CONTAINER` and runtime checks. |
| Build cached? | Builder cache store. | `docker buildx du`, `--progress=plain` logs. |

## 8. `--output`: Outputs Can Also Be Filesystems, Tarballs, or OCI Archives

Buildx supports exporters beyond image loading and registry pushing.

| Output choice | Contents / destination | Scenario |
| --- | --- | --- |
| `--output type=local,dest=./out` | Exports **final/target stage filesystem** to a client directory. | Extracting HTML, binaries, or docs from an artifact stage. |
| `--output type=tar,dest=./out.tar` | Exports filesystem as a tarball. | Passing filesystem artifacts to another tool. |
| `--output type=oci,dest=./image.oci.tar` | Exports an **OCI image layout** archive where supported. | Offline OCI-standard image handoff or analysis. |
| `--output type=docker,dest=./image.docker.tar` | Exports a Docker image archive where supported. | Saving a Docker-format image to load into another Engine. |
| `--load` | Loads Docker image into image store. | Immediate local run after building. |
| `--push` | Pushes image/manifest to registry. | Release CI, multi-platform deployment. |

**A filesystem tar is not an image tar/OCI archive.** A `type=tar` archive is an exported filesystem; it **does not contain image config, history, and manifests for `docker load`**. Choose the proper image exporter when handing off runnable images.

### Example Exporting an Artifact with Buildx

A Dockerfile can define a target containing only the files to extract:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY message.txt .
RUN tr '[:lower:]' '[:upper:]' < message.txt > message.upper.txt

FROM scratch AS artifact
COPY --from=build /work/message.upper.txt /message.upper.txt
~~~

Export only stage `artifact`:

~~~bash
docker buildx build \
  --builder my-builder \
  --target artifact \
  --output type=local,dest=./artifacts \
  .
~~~

Expected result is `./artifacts/message.upper.txt` on the machine running the CLI/build client. You **do not gain a local runnable image** merely from exporting this file. With remote builders, local exporters write files on the client side, unlike container runtime bind mounts on a remote daemon.

### Avoid Exporting the Whole Filesystem Unintentionally

If you run `--output type=local` directly on a stage based on `alpine` or `node`, the exporter writes that entire stage's OS filesystem into the output directory. Create a `FROM scratch AS artifact` stage holding strictly the files you want to extract, as shown above.

## 9. External Cache Is Not a Release Image

In a Buildx pipeline:

~~~bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.org/team/web:cache,mode=max \
  --cache-from type=registry,ref=registry.example.org/team/web:cache \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

Once placeholders and credentials are replaced, this performs **two distinct groups of actions**:

1. Exports cache to `web:cache` so future builds can reuse intermediate steps.
2. Exports the release image to `web:1.0` so runtimes or users can pull it.

Never switch deployment manifests from `web:1.0` to `web:cache`. Cache holds builder records and metadata, **not the application's runtime image contract**.

### Cache Modes to Know

- `mode=min`: exports cache limited to layers/results required for the final output image.
- `mode=max`: exports cache for more intermediate steps/stages, often helpful for multi-stage builds or repeated pipelines, at the cost of larger storage size and broader data exposure.
- `inline` backend attaches cache metadata to the exported image; backend choice and scope depend on driver, frontend, version, and image export method.
- `local`/`registry`/`gha` and other backends have specific prerequisites and limits; do not assume every backend works identically on every builder.

**Security note:** Intermediate caches can hold data absent from the final runtime image. Never copy credentials into an earlier stage assuming multi-stage separation alone keeps them safe; cached data can remain on the builder or get exported to a registry if configured.

## 10. Experiment: Build Finishes with Cache Only, No Local Image Yet

This lab uses a dedicated builder named `bk-output-lab` to compare three states: **cache-only**, **loaded image**, and **exported file artifact**.

**Prerequisites:** Docker Engine running Linux containers, Docker CLI with Buildx plugin, permission to create a `docker-container` builder, ability to pull `alpine:3.21`, and sufficient disk space. Run only on an authorized lab Docker Engine, never production. Multi-line commands use Bash/Zsh syntax; on PowerShell, write on one line or adjust line continuations.

### Step 1 — Prepare the Build Context

In a new directory `cache-output-lab/`, create:

~~~text
cache-output-lab/
├── Dockerfile
├── message.txt
└── .dockerignore
~~~

Contents of `message.txt`:

~~~text
hello from BuildKit cache vs output
~~~

Contents of `.dockerignore`:

~~~dockerignore
.git
exported/
*.log
~~~

The `exported/` directory will be created during the file-export step later; ignoring it prevents subsequent builds from pulling exported outputs back into the context.

Contents of `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY message.txt ./message.txt
RUN tr '[:lower:]' '[:upper:]' < message.txt > message.upper.txt

FROM scratch AS artifact
COPY --from=build /work/message.upper.txt /message.upper.txt

FROM alpine:3.21 AS runtime
COPY --from=artifact /message.upper.txt /message.upper.txt
CMD ["cat", "/message.upper.txt"]
~~~

This design serves two purposes:

- Final stage `runtime` defines `CMD` to run in a Docker container.
- Stage `artifact` builds on `scratch` with a single file, suited for `type=local` export.

### Step 2 — Check for Colliding Builders and Images First

~~~bash
docker context show
docker buildx ls
docker image ls cache-vs-output-lab
~~~

If builder `bk-output-lab` or image `cache-vs-output-lab:1.0` already exists from other work, **pick different names for the entire lab**. Never delete existing builders/images without knowing their owner. Run the following steps inside `cache-output-lab/` so `.` resolves to the right context.

### Step 3 — Create an Independent `docker-container` Builder

~~~bash
docker buildx create --name bk-output-lab --driver docker-container --bootstrap
docker buildx inspect bk-output-lab --bootstrap
~~~

Creating the builder may start a separate BuildKit container on the target Docker Engine. **This lab omits `--use`**, so commands specify `--builder bk-output-lab` explicitly without altering the default builder for other work.

### Step 4 — Build Without Requesting an Exporter

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --progress=plain \
  --tag cache-vs-output-lab:1.0 \
  .
~~~

In a standard `docker-container` setup **without `default-load` enabled**, Buildx typically prints a warning similar to:

~~~text
No output specified with docker-container driver.
Build result will only remain in the build cache.
~~~

This is an **illustrative message**, not an exact string guaranteed across versions. The build still succeeds; however, **no image has been exported to the local image store**.

Verify:

~~~bash
docker image ls cache-vs-output-lab
docker image inspect cache-vs-output-lab:1.0
~~~

If the image did not exist beforehand and the builder lacks `default-load`, `docker image ls` shows nothing and `docker image inspect` reports not found. **This is the expected experimental result**—do not "fix" it by clearing caches.

Also check:

~~~bash
docker buildx du --builder bk-output-lab
~~~

`docker buildx du` reports cache usage on the specified builder where supported. It records reusable step data, **not proof that an image was loaded**.

### Step 5 — Rebuild the Same Source and Load the Image with `--load`

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --progress=plain \
  --tag cache-vs-output-lab:1.0 \
  --load \
  .
~~~

Because earlier steps were already computed and cache remains valid, BuildKit output should show multiple `CACHED` lines. **Despite cache hits**, the builder still executes the **export/load** step to the image store.

Inspect the image and run a container:

~~~bash
docker image ls cache-vs-output-lab
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' cache-vs-output-lab:1.0
docker run --rm cache-vs-output-lab:1.0
~~~

Expected container output:

~~~text
HELLO FROM BUILDKIT CACHE VS OUTPUT
~~~

**Experimental takeaway:** The image appeared because of `--load`, not because this build "used less cache." Cache is internal computation/storage; the exporter delivers results to Docker Engine.

### Step 6 — Export Only the File Artifact

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --target artifact \
  --output type=local,dest=./exported \
  --progress=plain \
  .
~~~

After building, open `exported/message.upper.txt` in an editor or read it locally. It contains the uppercase string shown above. **No image tag is needed** for exporting files.

This proves the `type=local` exporter creates **filesystem artifacts**, unlike `--load` which creates a **Docker image in the image store**. Because `exported/` is ignored, it does not accidentally alter the build context on later builds.

### Step 7 — Clean Up Only Lab Resources

~~~bash
# Remove only the lab image when no containers reference it
docker image rm cache-vs-output-lab:1.0

# List builders first; remove only the builder you created in step 3
docker buildx ls
docker buildx rm bk-output-lab
~~~

`cache-output-lab/`, including `exported/`, resides on the host and **is not automatically removed** when deleting the image/builder; retain or delete it manually as needed. Build cache may be freed when removing the builder depending on driver/state/options; **do not rely on unverified cleanup side effects**.

Never run `docker system prune -a` or `docker buildx prune -a` on a shared builder just to clear data from this lesson. If `docker image rm` reports the image is in use by a container, stop and inspect which container references it rather than reflexively adding `-f`.

## 11. Exporting an Image Archive Instead of Loading or Pushing

Sometimes a pipeline does not allow the builder to push directly, yet must hand off an image offline to another stage. With supporting Buildx exporters and backends:

~~~bash
# Sample Docker image archive export; requires a real Dockerfile/context
docker buildx build \
  --output type=docker,dest=./web-image.tar \
  --tag web:1.0 \
  .
~~~

A receiving environment can use `docker image load` with a compatible Docker archive format:

~~~bash
docker image load -i ./web-image.tar
docker image ls web
~~~

If the goal is a standard **OCI image layout**:

~~~bash
docker buildx build --output type=oci,dest=./web-image.oci.tar .
~~~

**Do not confuse them:** `type=oci` exports an OCI layout archive, while `type=tar` exports a **root filesystem** tarball. Which tool opens an OCI archive depends on compatibility and the recipient's policies. Do not assume `docker image load` supports every OCI tarball variation across all versions without testing.

To prevent exported artifacts from leaking back into the build context, write export files to a separate directory outside the context or configure ignore rules before rebuilding.

## 12. Multi-Platform: Multi-Platform Cache vs. Image Index Output

A multi-architecture build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

The builder must be able to build each platform: matching native workers, cross-compilation, or emulation where appropriate. On success, the registry stores an **image index** pointing to per-platform manifests.

**What not to infer:**

- Having `linux/arm64` data in cache does not prove the registry holds an ARM64 variant.
- A single-platform `--load` result does not prove a multi-platform image index was loaded.
- Identical tag names in the local image store and registry do not guarantee matching digests or platforms.
- Local `docker image inspect` reports only on the image stored/shown by that daemon; to inspect a registry index, use `docker buildx imagetools inspect`.

Verify after pushing:

~~~bash
docker buildx imagetools inspect registry.example.org/team/web:1.0
~~~

Inspect the list of manifests/platforms and digests published by the registry. **Deployability** still requires runtime testing on target hosts, because a matching architecture manifest does not guarantee binaries and libraries run properly.

## 13. Why Cache Hits Do Not Guarantee Reproducible Builds

Cache reuses steps whose inputs the builder treats as equivalent. It **is not a guarantee** that identical source always yields identical output across all times and builders.

Example:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

On repeated builds where `RUN` hits cache, the builder never queries the package repository again. Yet once cache is evicted or the base image updates, installed package versions can change depending on repository state and timing. Therefore:

- Base image tags can change underlying contents; pin by verified digest when exact pinning is needed.
- Package managers should use lockfiles/pinning or controlled mirrors suited to reproducibility requirements.
- Build arguments, platforms, toolchains, timestamps, networks, and external data can all affect artifacts.
- Both "hot cached builds" and "cold uncached builds" must be tested against quality standards.

**Never use `--no-cache` as your sole test to claim an image is safer.** It bypasses step cache; it does not verify origins, scan CVEs, update base images, or fix code.

## 14. Security and Trust Boundaries of External Cache

Intermediate stage caches can contain:

- Internal source code absent from the final runtime image.
- Downloaded dependencies, compiler outputs, and temporary files.
- Unwanted sensitive data if a Dockerfile `COPY`ed secrets and deleted them in a later step.
- Cache metadata describing build steps or runner environments.

Anti-pattern example:

~~~dockerfile
# DO NOT DO THIS: secret data can linger in layers/caches
FROM alpine:3.21
COPY token.txt /tmp/token.txt
RUN echo "using token" && rm /tmp/token.txt
~~~

Deleting in a later `RUN` does not erase bytes from the layer created by `COPY`. When using `--cache-to mode=max`, the scope of exported intermediate data must be carefully evaluated.

### Using Secret Mounts Properly

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=registry_token \
    test -s /run/secrets/registry_token
~~~

Secrets are supplied temporarily by BuildKit to that `RUN` step if passed at build time. This avoids copying secret files into filesystem layers, though you must still ensure scripts do not deliberately write secrets to logs, cache mounts, or artifacts.

**Do not confuse secret mounts with cache mounts:** secrets are for sensitive data needing restricted access; cache mounts are for reusable data. Never use shared cache paths to store credentials.

### Cache from Untrusted Branches

In CI/CD:

1. Separate **release image push** permissions from **cache write** permissions.
2. Never allow untrusted pull requests to overwrite cache consumed by privileged release jobs without verification.
3. Scope cache refs/namespaces by branch and environment.
4. Lock down credentials for registries, runners, and Docker/BuildKit daemons.
5. Apply image scanning, SBOMs, provenance/signing per supply-chain requirements; **cache hits never replace these checks**.

## 15. Observing and Managing Cache in the Right Place

List builders:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Check cache for the selected builder:

~~~bash
docker buildx du

# For an explicitly named builder
docker buildx du --builder bk-output-lab
~~~

Check Docker Engine storage summary:

~~~bash
docker system df
docker system df --verbose
~~~

These two command groups **do not measure the exact same thing**. BuildKit cache can live inside a separate builder's container/volume/backend; local images live in the daemon's image store. Storage accounting and layer sharing also vary across drivers, image stores, and system configurations.

### Pruning Cache Is Different from Deleting Images

| Action | Primary target | Should it be used to "delete an image"? |
| --- | --- | --- |
| `docker image rm IMAGE` | Image reference in Docker Engine. | **Yes**, for the right image with no dependent containers. |
| `docker buildx prune` | Selected builder's cache per filters/options. | **No**; it targets cache, not image tags directly. |
| `docker buildx rm BUILDER` | Builder instance and potentially associated state per driver/options. | **No**; that is builder lifecycle management. |
| `docker system prune` | Multiple unused Docker resource types per conditions. | **No** if you only want to remove a specific image. |
| `docker container rm CONTAINER` | Created container. | Only when intending to remove a container, not images/caches. |

On shared CI builders, configure quotas/retention and monitor garbage-collection impacts. Avoid broad pruning while other pipelines are actively building or relying on warm caches for releases.

## 16. Common Troubleshooting Table

| Symptom | What to check | Inspection / resolution |
| --- | --- | --- |
| Buildx reports success yet `docker image ls` lacks image. | `docker-container`/remote builder lacked Engine-loading output. | `docker buildx ls`, check output flags, pass `--load` or `--push` as needed. |
| Passed `-t web:1.0` yet still missing locally. | Tagging does not trigger an image exporter by itself. | Identify driver and exporter; verify `--load`/`--push`. |
| Passed `--push` yet laptop lacks image. | Image was pushed to registry, not auto-loaded locally. | `docker buildx imagetools inspect` at registry; pull/load locally if needed. |
| `--load` fails with multiple platforms selected. | Docker exporter/image store has multi-platform limits. | Try single platform or `--push`; check Engine/image store features. |
| Cache hit yet runtime image still absent on registry. | Cache import/export succeeded without exporting image. | Distinguish `--cache-to` from `--push`; inspect image ref/manifest separately. |
| `--cache-from` passed yet build remains slow. | Wrong cache ref, different builder/driver, registry permissions, changed inputs. | `--progress=plain`, verify cache ref, platform, and import logs. |
| `docker buildx du` shows data while `docker system df` differs. | Cache lives in a builder backend separate from the image store. | Inspect driver, builder, and per-storage-system metrics. |
| `type=local` exports huge file tree. | Exporter dumped target stage's entire filesystem. | Create `FROM scratch AS artifact` stage containing only needed files. |
| Have `out.tar` yet `docker load` reports invalid format. | Used `type=tar` filesystem instead of image archive. | Choose `type=docker` or compatible OCI exporter and verify consumer tool. |
| Registry rejects `--push` or `--cache-to`. | Not logged in, wrong token scope, registry lacks cache media type support, out of quota. | Check push rights per ref, cache backend, TLS, proxy, quota. |
| Build succeeds yet `docker run` says `No such image`. | Image absent in active daemon's store or wrong name/tag. | Check context, builder, `--load`, `docker image ls`, and exact name. |
| Image loaded yet container runs old version. | Building does not recreate existing containers. | Compare image ID with `docker container inspect`; recreate per workflow. |
| Registry platform looks right yet runtime fails. | Incompatible binary/dependency/runtime, missing tests. | Inspect manifests and run smoke/integration tests on target host. |
| Image/tag persists after cache cleanup. | Cache and image store have separate lifecycles. | `docker image ls`; run `docker image rm` when appropriate. |
| `buildx du` still shows data after `docker image rm`. | Builder cache records still exist. | Manage builder cache separately per policy; keep if still useful. |

### Investigation Flow for "Built Successfully, Cannot Run Image"

1. **Right Docker Engine and builder?** Run `docker context show`, `docker buildx ls`, `docker buildx inspect`.
2. **Did the build really succeed?** Check `--progress=plain` logs and Buildx exit code.
3. **Which output was selected?** None, `--load`, `--push`, `--output type=local`, or archive?
4. **Verify at the exact export destination.** Local image store uses `docker image inspect`; registry uses `imagetools inspect`; file artifacts check client files.
5. **Verify platform and image identity.** Tag/digest, CPU architecture, image index, runtime dependencies.
6. **Verify live container.** Only once the image sits on the target daemon, run `docker run`/Compose and inspect logs/health to confirm the app works.

Never treat "BuildKit step `CACHED`" as proof of a successful deployment.

## 17. CI/CD Case Study: Separate Cache, Separate Release Image

Suppose a pipeline builds an app on a fresh runner for every commit. The team wants faster builds using registry cache while ensuring production hosts pull verified release artifacts.

Command template when **a real registry, credentials, and suitable builder exist**:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.org/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/api:buildcache,mode=max \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

The pipeline should verify both outputs **independently**:

| Verification area | Evidence to record | Purpose |
| --- | --- | --- |
| **Cache** | Cache backend/ref, import/export status, cache hit rate, build duration. | Accelerate subsequent builds. |
| **Release image** | Repository/tag, digest, platform manifests, SBOM/provenance/signatures per policy. | Deployability, auditing, and rollback. |
| **Runtime** | Exact image digest running on containers/nodes, status, and health checks. | Confirm the application operates properly. |

Example after pushing:

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.2
~~~

If cache export fails while image push succeeds depending on pipeline error handling, the **release artifact may still be valid**, affecting only next-build speed. If cache export succeeds while image push fails, **you cannot declare a release** merely because `:buildcache` holds data. In CI, check per-step status and require the release job to verify the image digest in the registry.

### Combining with Compose / Deployment

A Compose file uses:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.4.2
    restart: unless-stopped
~~~

This is an example; the registry must exist, the image must be pushed, and hosts must have pull access. `docker compose pull` reads the **release image**, never BuildKit's cache ref. For exact reproducibility, pin images by verified digests under organizational source verification rules.

## 18. Self-Check Questions

**Question 1.** `docker buildx build --builder bk-output-lab -t app:1.0 .` succeeds on a `docker-container` builder without `default-load`. Why can `docker image ls app` be empty?

*Hint:* No output exporter was selected; the result remained in builder cache. Use `--load` for local loading or `--push` for a registry.

**Question 2.** Is `--cache-to type=registry,ref=...:cache` equivalent to `--push` of image `...:1.0`?

*Hint:* No. They export two different products for two different purposes. A cache ref does not automatically become a release image.

**Question 3.** After `--load`, the image appears locally. Can you conclude production nodes already have that image?

*Hint:* No. The image exists only in the loaded Docker Engine's image store; other nodes must pull/import/deploy per workflow.

**Question 4.** Does the cache of `RUN --mount=type=cache,target=/root/.npm` automatically appear inside the runtime image?

*Hint:* No. It is mutable build-step storage, not committed into image filesystem layers.

**Question 5.** How do exporters `type=tar` and `type=docker` differ?

*Hint:* `type=tar` exports a filesystem; `type=docker` exports a Docker image archive format suited for image tools.

**Question 6.** You have an AMD64/ARM64 image index in a registry. `docker image inspect` on your laptop shows only one platform; is that a contradiction?

*Hint:* Not necessarily. The local image store and registry index have different scopes. Use `imagetools inspect` to inspect the registry.

**Question 7.** Every step hits cache, yet no image artifact was written anywhere. Has the build been deployed?

*Hint:* Not yet. Cache hits only mean the builder reused results; you still need an exporter and deployment/runtime verification.

**Question 8.** Why should untrusted pull request CI not write to a cache ref trusted by release jobs?

*Hint:* Trust boundaries, write privileges, and intermediate cache contents can be compromised. Separate permissions and verify release artifacts.

**Question 9.** After deleting an image via `docker image rm`, `docker buildx du` still shows disk usage. Is that automatically a bug?

*Hint:* No. Builder cache has an independent lifecycle; space remains reported while cache records are retained.

**Question 10.** A pipeline uses both `--cache-to` and `--push`. Which step must be checked to confirm clients can pull the release?

*Hint:* Verify the image tag/digest and manifests/platforms in the registry after push; cache export is insufficient.

## 19. Buildx Build Verification Checklist

Before marking a build complete, confirm:

- [ ] Target builder and Docker context are correct; driver behavior is understood.
- [ ] Build logs/exit code confirm BuildKit solved all steps successfully.
- [ ] Proper **output exporter** was selected: `--load`, `--push`, `--output`, or verified default.
- [ ] Image was verified **at the output destination**: local Engine, registry, or archive/artifact.
- [ ] Tag/digest and architecture match the deployment target.
- [ ] Cache import/export is tracked **separately** from image export.
- [ ] For multi-platform builds, manifests/platforms were verified in the registry.
- [ ] Cache mounts, build cache, and filesystem tarballs are not confused with runtime images.
- [ ] CI cache has appropriate access controls, security policies, and cleanup.
- [ ] No secrets appear in layers, caches, or logs; BuildKit secret/SSH mounts used where needed.
- [ ] Smoke tests ran against a live container with runtime evidence captured, not stopping at `BUILD SUCCESS`.

This checklist distinguishes **build algorithm success**, **exported artifact delivery**, and **live deployed service**.

## 20. Summary

In BuildKit/Buildx, **cache is the source for reusing completed work**, whereas **build output is the artifact written by an exporter to a specific destination**. A successful build does not prove an image was loaded into Docker Engine, pushed to a registry, or written as a file artifact. `--load`, `--push`, and `--output` answer three export needs; `--cache-from`/`--cache-to` answer reusing results on future builds.

When facing "Buildx succeeded yet I cannot run the image," inspect **builder driver → chosen output → storage destination → tag/digest/platform → deployment command** rather than clearing cache reflexively. This approach supports build optimization, CI cache governance, and evidence-based supply-chain security while keeping acceleration data clearly separate from released products.

## Official References

- [Docker Docs — Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/): `--load`, `--push`, `--output`, `--cache-from`, and `--cache-to` options.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): `docker`, `docker-container`, remote/Kubernetes drivers, and load behavior.
- [Docker Docs — Build exporters](https://docs.docker.com/build/exporters/): image, registry, local, tar, and OCI/Docker archives.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): local, inline, registry, and suitable backends.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): cache and cache mount boundaries.
- [Docker Docs — Buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): inspecting build cache disk usage.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): checking images/indexes in a registry.
- [Docker Docs — Multi-platform images](https://docs.docker.com/build/building/multi-platform/): image indexes and multi-architecture build requirements.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts to keep credentials out of image layers.
