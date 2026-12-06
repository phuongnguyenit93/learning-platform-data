# Deleting a File in a Later Layer Does Not Remove Data from Earlier Layers

A Dockerfile might create a file in one `RUN` command and delete it with `RUN rm` in the next command. When starting a container, the file appears to be gone. However, **the file's data can still reside in the previously created layer** and remains part of the image that is stored, pushed to a registry, and downloaded. This is a foundational property of Docker's **multi-layer, read-only image** model.

Understanding this mechanism explains why images remain large after deleting data, why a secret copied into an image can still be extracted even after `rm`, and how to design safer Dockerfiles, BuildKit builds, and multi-stage builds. This topic belongs to **Images and Layers** in the learning journey covering Docker Engine, containers, networking, volumes, Dockerfiles, BuildKit, Compose, and controlled application operations.

After this lesson, you will be able to:

- Distinguish image layers, the container writable layer, and the merged filesystem seen by processes.
- Explain why deleting a file in a newer layer only **hides** content in older layers using whiteouts.
- Compare two Dockerfiles with identical final filesystems but different image sizes.
- Use `docker history`, `docker image inspect`, and `docker image save` to observe layer effects.
- Place creation and deletion of temporary files in the same step when appropriate, while using multi-stage builds and BuildKit cache/secret mounts for their intended purposes.
- Recognize the risks of putting credentials, private keys, tokens, or sensitive data into layers; choose remediation steps if accidentally published.

## 1. What Is a Docker Image Layer?

An image is a structured collection of **metadata** and **filesystem change layers** (filesystem diffs). During build, steps like `RUN`, `COPY`, or `ADD` can create layers containing new files, modified files, and file deletion markers. These layers are stored and reused via the Engine/registry's content-addressing mechanisms.

Conceptually, an image can be visualized as follows:

~~~mermaid
flowchart BT
    A["Base layer: minimal filesystem"] --> B["Layer: install libraries"]
    B --> C["Layer: COPY application"]
    C --> D["Layer: modify or delete files"]
    D --> E["Merged filesystem seen by container"]
~~~

The diagram illustrates the **order in which changes are applied**, not that Docker overwrites content directly inside old layers. Each created layer is fundamentally **immutable**. An upper layer can obscure, add to, or replace content in the final filesystem interface; the content already saved in lower layers is never edited retroactively.

| Term | Characteristics | Example |
| --- | --- | --- |
| Base image | Starting point containing base filesystem and metadata | `alpine:3.21` |
| Image layer | Stored filesystem change, normally read-only when using the image | A `RUN` command creating `/tmp/data.bin` |
| Image config | Metadata such as environment, user, command, entrypoint | `ENV`, `CMD`, `USER` |
| Manifest/digest | Content-based references to image components | `registry.example/app@sha256:...` |
| Container writable layer | Private writable layer created when running a container | A new file created at runtime |
| Merged filesystem | Filesystem view after merging image layers and writable layer | What a process sees with `ls` |

Not **every Dockerfile line creates a data-bearing filesystem layer**. Instructions such as `CMD`, `ENV`, or `WORKDIR` may only alter metadata/configuration; build history may show `0B` entries. Conversely, a `RUN` step can modify the filesystem and create a diff depending on contents and build mechanics. This lesson focuses on steps that create, modify, and delete files across persisted layers.

## 2. Why Does Deleting a File in a Later Layer Not Delete the Original File?

Suppose layer A adds `/opt/data/large.bin`. A later step creates layer B requesting deletion of that file. When assembling the final filesystem, layer B marks that the path no longer appears. However, **the payload of `large.bin` in layer A still exists**, because layer A is a separate component of the image.

~~~mermaid
flowchart TD
    A["Layer A: ADD /opt/data/large.bin (8 MiB)"] --> B["Layer B: RUN rm /opt/data/large.bin"]
    B --> C["Merged view: large.bin not visible"]
    A --> D["Layer A still holds bytes of large.bin"]
    B --> E["Layer B holds deletion marker / whiteout"]
    D --> F["Image still references layer A"]
    E --> F
~~~

In OCI/Docker image formats using tar-based layer diffs, deletions are typically represented with a **whiteout**. When unpacking layers to apply changes, the layer handler interprets special names like `.wh.<filename>` as an instruction to hide/delete an entry from lower layers in the merged filesystem. For whole directories, an opaque marker (such as `.wh..wh..opq`) obscures corresponding entries from earlier layers.

Illustrative directory example:

~~~text
Layer A (stored):
  /opt/data/large.bin           8 MiB
  /opt/data/config.txt          a few bytes

Layer B (diff):
  /opt/data/.wh.large.bin       marker hiding the lower file

Final container view:
  /opt/data/config.txt          readable
  /opt/data/large.bin           does not exist
~~~

A whiteout is **a representation of a change inside a layer**, not necessarily a regular file you see when running `ls` inside a container. Actual host storage depends on the snapshotter/storage driver, such as OverlayFS. What matters is that the previous content still belongs to layer A.

### 2.1. From Image Layers to Container Writable Layers

When running `docker run IMAGE`, Docker creates the container's filesystem from read-only image layers and adds a **writable layer** on top. In many Linux environments, OverlayFS supports representing lower layers (read-only), the upper layer (writable), and the merged view.

- Container creates a new file: the file belongs to that container's writable layer.
- Container edits an existing file from the image: the system may perform **copy-up** before writing the new version to the writable layer.
- Container deletes a file from the image: the merged filesystem no longer shows the file, yet the underlying layer in the image remains intact and unmodified.
- Removing the container: the private writable layer is typically deleted; image layers can continue to be used by other containers.

Named volumes and bind mounts operate under separate mount mechanisms and can obscure image paths. They are **not** an image layer. When a file is written to a volume, its storage and data lifecycle differ from files written into a container's writable layer.

## 3. Dockerfile Example: Deleting a File in a Subsequent `RUN` Command

Create a dedicated lab directory with two Dockerfiles. This example uses `alpine:3.21`, `dd`, and random data to make size differences easy to observe. The test file contains no real data or secrets.

Structure:

~~~text
layer-lab/
├── Dockerfile.bad
└── Dockerfile.good
~~~

### 3.1. `Dockerfile.bad`: Creating and Deleting in Two Separate Steps

~~~dockerfile
FROM alpine:3.21

# New layer containing roughly 8 MiB of random data.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8

# Next layer removes the path from the final view.
RUN rm /tmp/payload.bin

CMD ["sh"]
~~~

The two `RUN` lines are the focal point. After the first step, the builder has a snapshot containing `/tmp/payload.bin`. The next `RUN rm` step only records the deletion change into a subsequent snapshot/layer. The final image still needs the earlier layer to reconstruct the filesystem state.

Build:

~~~bash
docker build -f Dockerfile.bad -t layer-demo:bad .
~~~

Check the file inside a container:

~~~bash
docker run --rm layer-demo:bad sh -c 'if [ -e /tmp/payload.bin ]; then echo visible; else echo absent; fi'
~~~

Expected output:

~~~text
absent
~~~

This result only confirms **the file is hidden from the merged filesystem**. It does not prove the file's bytes are absent from the image.

### 3.2. `Dockerfile.good`: Creating and Deleting Within the Same Step

~~~dockerfile
FROM alpine:3.21

# File exists only during execution of this RUN step.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8 \
    && rm /tmp/payload.bin

CMD ["sh"]
~~~

Build and run:

~~~bash
docker build -f Dockerfile.good -t layer-demo:good .
docker run --rm layer-demo:good sh -c 'if [ -e /tmp/payload.bin ]; then echo visible; else echo absent; fi'
~~~

From inside the container, the result is also `absent`. However, because the file was created **and deleted within the same `RUN` step**, the diff stored for that step does not need to contain the temporary file's data. The final image size is therefore closer to the Alpine base image.

> **Security boundary:** combining creation/deletion into a single `RUN` is a good way to avoid unnecessary temporary data in committed layers; it is **not** a recommended way to handle secrets. Sensitive data can still pass through build context, logs, metadata, execution environment, or other caches. For secrets, use BuildKit secret mounts and proper authorization controls.

### 3.3. Inspecting Image Size and Layer History

Run in the host terminal:

~~~bash
docker image inspect --format '{{.Size}}' layer-demo:bad
docker image inspect --format '{{.Size}}' layer-demo:good
docker history layer-demo:bad
docker history layer-demo:good
~~~

`docker image inspect --format '{{.Size}}'` returns the image size in bytes from metadata. In this experiment, `bad` is typically larger than `good` by roughly the size of the random file (plus overhead). `docker history` shows the steps the image was built from and estimated sizes per change.

| Observation | `layer-demo:bad` | `layer-demo:good` |
| --- | --- | --- |
| `ls` inside container | Does not see `payload.bin` | Does not see `payload.bin` |
| Step storing 8 MiB of data | Has a layer containing the random file | File deleted before snapshot was committed |
| Subsequent deletion layer | Has delete/whiteout operation | No separate layer needed just to delete the file |
| Total image size | Can still contain roughly 8 MiB | Closer to the base image |
| Test data in built image | Extractable from earlier layer | Not in the final diff of the `RUN` step |

Note: exact byte counts vary by Docker version, builder, base image, compression, and metadata. Random data compresses less than all-zero bytes, making packaging effects easier to observe. Do not draw conclusions about registry storage from `Size` alone because Docker can use compressed layers and share duplicate layers.

Inspect shared/unique space on your machine:

~~~bash
docker image ls
docker system df
docker system df -v
~~~

Layers across multiple images can be **shared**. Thus directly summing the size column across all images does not necessarily equal actual physical disk usage. `docker system df -v` helps distinguish shared data, unique portions, and build cache in supported environments.

## 4. Distinguishing `docker history`, `image inspect`, and `image save`

Observation commands answer different questions:

| Command | Question Answered | Limitations |
| --- | --- | --- |
| `docker history IMAGE` | Through which steps was the image built, and roughly how large was each? | History does not display full file contents of layers |
| `docker image inspect IMAGE` | What are the image ID, tags, digests, config, size, and metadata? | Not a tool to list every file or extract secrets |
| `docker image save --output FILE IMAGE` | Saves image/layer components into a transferable archive | Archive can contain content from old layers even if deleted in newer layers |
| `docker export CONTAINER` | Exports a container's merged filesystem without full image layer history | Not equivalent to `docker save`; volumes are not exported as expected |

With the two safe sample images above, compare archive sizes:

~~~bash
docker image save --output bad-image.tar layer-demo:bad
docker image save --output good-image.tar layer-demo:good
~~~

On Linux/macOS, use `ls -lh bad-image.tar good-image.tar`; in PowerShell, use `Get-Item bad-image.tar, good-image.tar | Select-Object Name, Length`. Because `docker image save` stores the image along with its layer components, the `bad` archive is noticeably larger. This is an independent verification beyond running `ls` inside the container.

**Never publish archives of real images containing secrets for demonstration.** This experiment creates only random data, safely designed for learners to observe the mechanics. When handling real images, only authorized personnel may access and inspect layers.

### 4.1. Why Does `docker export` Differ?

If you create a container from the `bad` image and export its merged filesystem, `payload.bin` does not appear because the deletion layer obscured the path:

~~~bash
docker create --name layer-export-demo layer-demo:bad
docker export --output merged-filesystem.tar layer-export-demo
docker rm layer-export-demo
~~~

`docker export` captures the container's final merged filesystem view (without complete image layer history structure). By contrast, `docker save` packages the image so it can be `docker load`-ed with reusable layers. Therefore, **never use `docker export` output to claim sensitive files are gone from the original image**.

For containers with volumes, `export` does not replace volume backups. In operations, manage volumes, images, and writable layers as distinct data categories.

## 5. Updating a File in a Later Layer Can Also Bloat an Image

The issue does not occur solely with `rm`. If layer A contains a 20 MiB file and layer B **completely replaces its contents** with another 20 MiB version, the merged filesystem shows only the new version, yet the image can still retain both versions across separate layers.

Illustrative example:

~~~dockerfile
FROM alpine:3.21
COPY large-config-v1.bin /opt/app/config.bin
COPY large-config-v2.bin /opt/app/config.bin
~~~

This illustrates the mechanism, not a file set to create in the lab. Across separate `COPY` instructions with real content changes, the builder can store the version from the earlier step and the version from the later step. Beyond bloating size, this build style can retain old content the author assumed was replaced.

Therefore:

- Bring only the right final artifact into the image; avoid copying an entire build directory only to clean up in a later layer.
- Avoid repeatedly updating large files across multiple layer-creating steps.
- Use `.dockerignore` to block non-runtime files from the build context.
- For data that changes while the application runs, consider volumes or external storage systems outside the image.

**Images** suit immutable application code and dependencies; **volumes** suit data that must survive container replacement. Using an image as a container for frequently updated business data increases build/push/pull costs and introduces data risks during rollbacks.

## 6. Lessons on Caching: Why Dockerfile Ordering Matters

BuildKit can leverage cache from earlier build steps. Keeping dependencies in stable layers reduces build time, while still ensuring unneeded files do not enter the final image.

Example Node.js application:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

COPY src/ ./src/
USER node
CMD ["node", "src/server.js"]
~~~

Here, `COPY package.json package-lock.json` is placed before `COPY src/` so routine source edits do not invalidate the dependency installation cache, provided manifests and other inputs stay unchanged. BuildKit's `--mount=type=cache` supplies an npm cache during execution **without copying that entire npm cache into the final image layer**; dependencies installed in `node_modules` remain in the image if needed by the app.

Avoid writing:

~~~dockerfile
# Suboptimal example:
FROM node:24-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN rm -rf /root/.npm
~~~

If `npm ci` wrote cache in the previous layer, `RUN rm -rf /root/.npm` in the subsequent layer only hides the cache contents without removing those bytes from the image. Some caches may also be written to other paths; check per package manager.

BuildKit-cached contents and actual image layers have **different lifecycles**. Builder cache can occupy disk on the build machine without necessarily becoming a layer of the pushed image; meanwhile, metadata or intermediate builds can still be sensitive. `docker builder prune` affects local build cache and can slow subsequent builds; never treat it as a "secret cleanup" substitute for fixing the source.

## 7. Security Impact: Deleting a Secret After `COPY` Is Too Late

This is the most severe consequence of the lesson. Suppose a Dockerfile has two steps:

~~~dockerfile
# UNSAFE PATTERN — ILLUSTRATIVE ONLY, NEVER PRACTICE WITH REAL SECRETS
FROM alpine:3.21
COPY .env /app/.env
RUN rm /app/.env
~~~

An inspector might run the container and see `.env` is gone. However, the file was saved into a layer from the earlier `COPY` step. If the image is pushed to a registry or shared with third parties, the secret contents in the earlier layer **risk being extracted**.

Similarly, these patterns are dangerous:

- `COPY id_rsa /root/.ssh/id_rsa` followed by `RUN rm /root/.ssh/id_rsa`.
- `RUN echo "TOKEN=..." > /tmp/token` followed by deleting it in a later `RUN`.
- Using `ARG` or `ENV` with passwords/tokens during build; data can surface in metadata, history, provenance, or logs depending on usage and build system.
- `COPY . .` accidentally bringing `.env`, private keys, `node_modules`, or credential directories from the host into the build context.

**Rule:** secret material must never enter any distributable layer or build metadata, even if the file is no longer visible in the final container.

### 7.1. Blocking Sensitive Files Before Entering the Build Context

Create `.dockerignore` in the build context directory:

~~~dockerignore
.git
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
.npmrc
node_modules
coverage
dist
~~~

This is an illustrative list. Tailor it to your project: for example, `dist` might be an artifact you need to copy if your build workflow relies on it. `.dockerignore` reduces files sent in the **build context**, yet does not replace secret management or Dockerfile verification. If a Dockerfile uses another build context or additional contexts, apply matching controls.

### 7.2. BuildKit Secret Mounts: Temporary Build-Time Provisioning

When a build requires credentials to access private dependencies, use a BuildKit secret mount. Syntactic example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./

# Supply .npmrc only during this RUN step; never COPY into a layer.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm npm ci --omit=dev
~~~

In Bash/zsh or PowerShell (single line), supply the secret file from the build machine:

~~~bash
docker build --secret id=npmrc,src=.npmrc -t private-demo:local .
~~~

This is a **replacement pattern** for the dependency installation step of a project with a private registry, not a standalone runnable example unless you have matching `package.json`, lockfile, and `.npmrc`. The secret mount is present only while the authorized `RUN` step executes and is not automatically committed into image layers. Commands inside the step must still avoid intentionally copying, echoing, or logging secret content into artifacts/logs.

If no private registry is needed, just use plain `npm ci`. Never create or use dummy secrets only to write them into an image and "try deleting them" in this lesson.

### 7.3. What If a Secret Was Already Put Into an Image?

If you suspect an image ever contained credentials:

1. **Revoke or rotate the secret immediately** per system capabilities; assume the credential may be compromised, especially if pushed or shared.
2. **Determine exposure scope:** which tags/digests contain that layer, registries, CI artifacts, build caches, developer machine copies, and environments that pulled it.
3. **Fix the Dockerfile and build context** to prevent secrets from entering the image; build a **new clean artifact** and verify it before release.
4. **Update image references in deployments**, avoiding continued use of the old digest; manage tag removal and registry garbage collection policies.
5. **Audit logs, caches, and artifacts** according to access and organizational policy. Deleting local tags does not guarantee every blob in the registry or every copy is gone.

Running `docker rmi`, `docker system prune`, or retagging on one machine **does not guarantee** removal of distributed data. Content-addressed images may still be referenced by another digest or retained by storage policies. Incident response must prioritize **invalidating credentials** and verifying a clean release first, then cleaning up copies per authorized policies.

## 8. Multi-Stage Builds: Carrying Only Needed Artifacts to Runtime

An effective design separates the build stage from the runtime stage and uses `COPY --from` solely for files actually needed. Example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder

RUN mkdir -p /out \
    && printf 'application ready\n' > /out/app.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt ./app.txt
CMD ["cat", "/app/app.txt"]
~~~

Build and run:

~~~bash
docker build -t multi-stage-demo:1 .
docker run --rm multi-stage-demo:1
~~~

The `runtime` image receives only `/out/app.txt` from the `builder` stage (plus base image and runtime metadata), without inheriting all temporary files or build tools from the builder stage. This shrinks final image size and component surface compared to trying to delete items after installing everything into one stage.

**Important note:** multi-stage builds do not make it safe to drop secrets into an earlier stage and assume everything is fine. Build stages and intermediate caches can still exist on the builder or inside exported caches. Always use secret mounts and avoid writing secrets into artifacts in every stage.

In real projects, combine:

- A `build` stage installing compilers, build dependencies, and producing artifacts.
- A `runtime` stage starting from an appropriate base image, copying needed binaries or output directories.
- Setting a non-root `USER`, limiting writable files/mounts, and providing runtime configuration via environment variables or a secret manager.
- Building/testing and releasing by image digest so staging/production run the exact tested artifact.

If using BuildKit to export cache to a registry, evaluate access controls and cache scope. Never export cache potentially containing sensitive data to unauthorized locations.

## 9. Is Deleting a File in a Running Container Different?

There is an easily confused parallel. When entering a running container and calling `rm` on a file that came from the image, Docker normally creates a deletion marker in the container's **writable layer**. That container no longer sees the file, yet:

- The original image remains unchanged, because image layers are immutable.
- **Another** container created from the same image still sees the file unless the image itself has a corresponding deletion layer.
- Removing the container does not alter image layers; it affects only the private writable layer and resources specified by cleanup flags.
- Volumes/bind mounts follow separate storage rules; deleting a file on a mount can **delete real data on the volume or host**, so exercise extreme caution.

Read-only comparison example:

~~~bash
docker run --rm alpine:3.21 sh -c 'ls -l /etc/alpine-release'
docker run --rm alpine:3.21 sh -c 'rm /etc/alpine-release; test ! -e /etc/alpine-release && echo hidden'
docker run --rm alpine:3.21 sh -c 'ls -l /etc/alpine-release'
~~~

The second command deletes the file inside **a temporary container** that exits with `--rm`. The third creates a fresh container from the Alpine image and still sees the file because the base image layer is unchanged. This illustrates container filesystems and **must not** be applied recklessly with `rm` to directories backed by volumes or application data.

## 10. Image Optimization Workflow to Avoid Redundant Layers

Before releasing an image, follow this verification sequence:

~~~mermaid
flowchart TD
    A["Source code and Dockerfile"] --> B["Block redundant files with .dockerignore"]
    B --> C["Design build/runtime stages"]
    C --> D["Build with BuildKit; secret mount if needed"]
    D --> E["Test functionality in container"]
    E --> F["Check history, size, components"]
    F --> G{"Redundant layers or secrets?"}
    G -->|Yes| H["Fix Dockerfile / cache / inputs"]
    H --> D
    G -->|No| I["Scan image and release digest"]
~~~

Guiding principles:

1. **Choose an appropriate base image:** minimize unnecessary dependencies without sacrificing security updates and necessary debuggability.
2. **Keep useful layers:** organize `COPY` and `RUN` for cache efficiency; do not create and delete large files across separate layers.
3. **Clean up at the right time:** for non-sensitive temporary data, create and remove within the same `RUN` when needed; for secrets, use secret mounts and keep them out of the image.
4. **Separate stages:** use multi-stage builds to transfer only runtime artifacts, avoiding compilers/caches/build tooling in the runtime image.
5. **Verify in practice:** compare `docker history`, `docker image inspect`, `docker system df`, and running processes; never rely solely on `ls` inside a container.
6. **Secure the supply chain:** govern base images/digests, dependencies, SBOMs, vulnerability scans, registry permissions, and build cache retention policies.

When optimizing layers, also balance **cache** and **size**. Collapsing an entire Dockerfile into one huge `RUN` harms caching and hurts maintainability; combine **operations that create and clean up the same temporary file**, while keeping stable dependency steps separate to leverage cache.

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | Check and Remediation |
| --- | --- | --- |
| Used `RUN rm` yet image stays large | File created in earlier layer; later layer only adds whiteout | `docker history IMAGE`, inspect Dockerfile; create/clean in same step or use multi-stage |
| Image looks small at runtime yet `docker save` archive is large | Merged filesystem hides file; archive still holds old layers | Compare `docker image save` and `docker export` per intended purpose |
| Replacing a file multiple times grows image | Old versions remain in stored layers | Copy only final artifact; reorder build steps |
| Deleted file with `rm` is hidden yet secret still leaked | Secret was `COPY`/`RUN`-ed into an earlier layer or metadata | Revoke secret, build clean, check registry/cache |
| Repeated builds do not install packages faster | Cache invalidated or cache mount not designed | Check `COPY` ordering, lockfiles, BuildKit cache |
| `.dockerignore` used yet file appears in image | File enters from another source, different build context, or build command | Check context, `COPY --from`, URL/downloads, and every `RUN` step |
| Image builds cleanly yet runtime misses files | Multi-stage only `COPY`-ed part of needed artifacts | Check builder stage output paths and `COPY --from` |
| Image deletes file yet another container sees it | Each container has its own writable layer or uses a different image/tag | Check `docker inspect` and actual image ID used |
| Ran `docker system prune` yet registry keeps layer | Cleanup only affects permitted local data | Manage registry retention/GC and revoke secrets if any |
| Disk usage does not equal sum of image sizes | Layers can be shared; build cache and volumes have separate lifecycles | `docker system df -v` and storage monitoring tools |

A short inspection sequence:

~~~bash
docker image ls
docker history layer-demo:bad
docker history layer-demo:good
docker image inspect --format '{{.Id}} {{.Size}}' layer-demo:bad
docker image inspect --format '{{.Id}} {{.Size}}' layer-demo:good
docker system df -v
~~~

If experimental images were already deleted or not yet built, `history`/`inspect` will report not found; substitute the exact image name under analysis. Never treat one machine's results as representative of the entire registry or all build architectures.

## 12. Hands-On Labs and Completion Criteria

### Lab A: Prove the File Is Hidden While the Layer Remains

1. Create `Dockerfile.bad` and `Dockerfile.good` as in Section 3 using `/dev/urandom` data; strictly never use real passwords or secrets.
2. Build `layer-demo:bad` and `layer-demo:good`.
3. Run both containers and confirm `/tmp/payload.bin` **does not appear** in either merged filesystem.
4. Compare `docker history` and `docker image inspect --format '{{.Size}}'`. Explain why both images share the same filesystem view yet differ in size.
5. Run `docker image save` for both test images and compare archive sizes to verify the earlier layer is still distributed.

### Lab B: Choose How to Fix a Dockerfile

Examine this hypothetical Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
COPY . .
RUN rm -rf test/ docs/ .env
CMD ["sh"]
~~~

Analysis: `COPY . .` may already have placed `test/`, `docs/`, and `.env` into a layer before deletion. Propose fixes:

- Add unnecessary paths to `.dockerignore` per project requirements, especially `.env`.
- Replace `COPY . .` with selective `COPY` of runtime components.
- If complex build steps are needed, separate builder/runtime stages and copy only the final artifact.
- For secrets truly needed at build time, supply them via BuildKit secret mounts; never write secrets into the Dockerfile or layers.

### Lab C: Distinguish Image, Container, and Volume

1. Run the three commands in Section 9 to confirm deleting a file in one container does not modify the image.
2. Explain why deleting a file **on a volume** has different consequences than deleting a file from read-only image layers.
3. Based on a sample project Dockerfile, point out which steps risk creating redundant layers and which only modify metadata.
4. List three pieces of evidence to collect before concluding an image is optimized: layer history, actual size, and runtime content/artifact verification.

### Cleaning Up Lab Data

Only after verifying these are images/archives created for the lesson, remove the local tags:

~~~bash
docker image rm layer-demo:bad layer-demo:good
~~~

`.tar` archives produced by `docker image save` reside on the host; delete them with your file management tool when no longer needed. Deleting tags does not guarantee every layer is freed immediately if other references remain. Never clean images, volumes, or caches belonging to other projects.

**Completion criteria:** you can explain immutable layers and whiteouts, prove that deleting a file in a new layer does not reclaim data stored in an earlier layer, compare two Dockerfiles with identical final filesystems but different sizes, and select safe build methods. This is essential knowledge for optimizing BuildKit, designing multi-stage images, protecting secrets, and publishing verifiable images.

### References

- [Docker: Image layers and image concepts](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/)
- [Docker: Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: docker image history](https://docs.docker.com/reference/cli/docker/image/history/)
- [Docker: docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
- [OCI Image Specification: Layer filesystem changes](https://github.com/opencontainers/image-spec/blob/main/layer.md)
