# Copy-on-Write and the Impact of Modifying Files in Read-Only Layers

## Objectives and Context

In the **Images and Layers** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we need to understand how Docker Engine organizes images and container filesystems. This knowledge explains why multiple containers share a single image yet can still modify files independently, why changing a small file sometimes grows writable layer usage significantly, and why deleting a file in a container does not necessarily shrink the image.

The module targets operational proficiency across Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, and Compose, as well as build optimization, resource control, supply-chain security, and deployment troubleshooting. The **copy-on-write (CoW)** mechanism connects all of those goals: it directly affects write performance, data management, container lifecycles, and release artifact safety.

After this lesson, learners will be able to:

1. Distinguish read-only image layers from each container's private writable layer.
2. Explain how a union filesystem handles reads, edits, creations, and deletions—specifically *copy-up* operations and *whiteout* markers.
3. Predict file state after `docker restart`, after container removal/recreation, and between two containers using the same image.
4. Distinguish files in the writable layer from files in named volumes, bind mounts, or `tmpfs`.
5. Understand copy-on-write's impact on disk usage, I/O, Dockerfile layers, build cache, and the removal of sensitive data.
6. Verify conclusions using `docker diff`, `docker image history`, `docker ps --size`, and related Docker commands.

> **Core idea:** "Read-only image layers" means **the underlying layers are never modified directly**. When an application writes to a file originating from a read-only layer, the storage driver can copy that file up to the container's writable region and edit the copy; the container sees the new result, while the original image and other containers continue seeing the old data.

## 1. From Image Layers to the Filesystem Seen Inside a Container

A Docker image typically consists of multiple filesystem content layers and configuration metadata. Image filesystem layers are immutable with respect to the artifact's content: when you want to change the image's code or packages, you create a new build rather than editing data inside old image layers. Many containers can share references to the same unpacked image layers on the host without copying the entire image each time a container is created.

When creating a container from an image, Docker Engine and its snapshotter/storage driver provide a dedicated **writable layer** for that container. Processes inside see a unified directory tree: directories and files from read-only layers appear as if part of an ordinary filesystem, while container changes are written to the separate region.

```mermaid
flowchart TB
    I["Image myapp:1.0"] --> L1["Lower layer 1<br/>OS, libraries"]
    I --> L2["Lower layer 2<br/>app code, default config"]
    L1 --> A["Filesystem view of A"]
    L2 --> A
    L1 --> B["Filesystem view of B"]
    L2 --> B
    UA["Writable layer A"] --> A
    UB["Writable layer B"] --> B
    A --> PA["Container A processes"]
    B --> PB["Container B processes"]
```

Two containers from the same image can run concurrently: if A modifies `/app/config.yml`, B does not automatically receive that change. Docker does not create a new image after every write operation.

### 1.1. Terms to Distinguish

| Term | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Image layer** | Filesystem content shareable across images/containers | Every layer is always a directory users should manage manually |
| **Read-only lower layers** | Image layers used as the read source for a container | Applications are completely unable to modify visible files |
| **Writable layer / upper layer** | Area holding changes specific to a container | Appropriate place to store long-term databases |
| **Merged view** | Filesystem tree seen by processes inside the container | An independent physical copy of all lower files |
| **Copy-up** | Promoting an object from a lower layer to the writable layer on modification | Always copies the entire image |
| **Whiteout** | Marker indicating a lower-layer entry must be hidden in the merged view | The entry's data was physically deleted from the image |
| **Volume/bind mount** | Storage attached at a path inside the container | Every write at that path goes to the writable layer |

On Linux, Docker can use OverlayFS-based mechanisms such as the `overlay2` storage driver or containerd's `overlayfs` snapshotter. Exact names and storage locations depend on Engine version, image store, host filesystem, and configuration. The `lowerdir`, `upperdir`, and `merged` examples below explain the **OverlayFS model** and do not apply verbatim to every storage driver or Docker Desktop setup.

### 1.2. OverlayFS Model: `lowerdir`, `upperdir`, `workdir`, `merged`

In a typical OverlayFS layout:

- **`lowerdir`** holds the image layers used as read-only sources, potentially multiple stacked layers.
- **`upperdir`** holds new files, copied-up files, and deletion markers created while the container runs.
- **`workdir`** is an internal scratch area required by OverlayFS; not where applications store data.
- **`merged`** is the unified view used by the container.

```mermaid
flowchart LR
    L["lowerdir<br/>/etc/app.ini = version 1"] --> M["merged<br/>/etc/app.ini"]
    U["upperdir<br/>initially has no app.ini"] --> M
    W["Process writes app.ini"] --> M
    M --> C["copy-up when needed"]
    C --> U2["upperdir<br/>/etc/app.ini = version 2"]
    U2 --> R["merged reads version 2"]
    L -. "Still keeps version 1" .-> R
```

**Never manually edit internal directories** of the storage driver such as `/var/lib/docker/overlay2` or containerd snapshotter paths. Docker Engine manages them, and external modifications can cause inconsistency, broken images/containers, or data corruption.

## 2. When Does Copy-on-Write Occur?

### 2.1. Reading an Image File: Usually No Copy Needed

When a process calls `open()` to read `/app/config.yml` and the file exists only in a lower layer, OverlayFS can serve that content directly from the lower layer. Creating a new container or reading files does not mean Docker has to copy-up every file into the writable layer.

If multiple containers read the same library in the base image, the image layers remain shared. The OS can leverage the page cache, though cache sharing depends on filesystem and kernel mechanisms; do not equate OS page cache with Docker's copy-on-write layer mechanism.

### 2.2. First Write to a Lower File: Copy-Up

When an application writes to or opens for modification a file that exists only in a lower layer, OverlayFS **typically copies up that entire file** to the upper layer before applying changes. Subsequent writes to the file now residing in the upper layer do not require another copy-up from lower.

For example, suppose an image contains a 700 MiB file `/app/report.db`. If an application modifies a few bytes in the middle of that file inside the writable layer, the first write can force OverlayFS to copy a huge file into the upper layer. This can generate I/O and disk usage disproportionate to the few bytes the application changed.

**Exceptions to understand:** Some OverlayFS optimizations, such as `metacopy`, can defer data copying when only metadata changes; reflinks or other snapshotters can behave differently. Therefore, stating "every file touch copies the entire content" is overly absolute. For Docker on standard OverlayFS, the file-level copy-up on write model is a solid baseline for predicting costs.

### 2.3. Creating a New File: Written Directly to the Writable Layer

If `/tmp/new.log` does not exist in any lower layer and that location is not separately mounted, it is created directly in the container's writable layer. There is no corresponding lower file to copy-up. Write traffic and new data still consume host disk/resources, even though they do not alter the image.

### 2.4. Deleting a Lower File: Creating a Whiteout to Obscure It

Suppose the image has `/app/default.conf`, and the application runs `rm /app/default.conf`. Docker cannot modify the read-only image layer directly, so the union filesystem records a **whiteout** in the writable region. In the `merged` tree, the file appears gone, yet the file's bytes in the lower layer remain intact for other containers to use.

If the upper layer is removed along with the container, the whiteout disappears too. A new container from the original image will see `/app/default.conf` again. In OverlayFS, hiding or replacing an entire directory may require appropriate opaque/whiteout markers; exact special-entry details depend on implementation.

### 2.5. `chmod`, `chown`, Rename, and Metadata Edits

Changing permissions or ownership can trigger a copy-up even without modifying file content, depending on the storage driver's metadata optimizations. Renaming/moving a file from a lower layer can also require operations on the writable layer and corresponding hiding markers; renaming an entire lower directory has specific OverlayFS constraints. Never assume "not changing bytes uses zero extra space."

| Operation on a Path Inside the Image | View Inside Container | Typical Consequence in Upper Layer |
| --- | --- | --- |
| `cat /app/a.txt` | Reads old content | No copy-up needed for read-only access |
| `printf ... > /app/a.txt` | File shows new content | Copy-up if file only existed in lower, then write |
| `touch /app/new.txt` | New file appears | New entry created in upper |
| `rm /app/a.txt` | File disappears | Whiteout hides lower entry |
| `chmod 600 /app/a.txt` | Permissions change in container | May copy-up metadata/file |
| `docker restart <container>` | Changes still persist | Same writable layer reused |
| Remove container and recreate from image | Reverts to image content | Old upper layer/whiteout discarded |

These descriptions apply when the path belongs to the union filesystem. **A path backed by a volume, bind mount, or `tmpfs` has its own lifecycle and write mechanism**, which must be checked before drawing conclusions.

## 3. Hands-On: Demonstrating Copy-Up, Whiteout, and Image Independence

**Environment:** Docker Engine on a Linux learning machine, Docker CLI permissions, registry access to pull `alpine:3.22` if not cached. Examples use names `cow07-*` and image `local/cow07-lab:1.0`; run only if they do not collide with existing resources. Never interact directly with storage driver internal directories.

### 3.1. Create an Image with Two Files in Read-Only Layers

Create an experimental directory `cow07-lab/` and a `Dockerfile`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /lab \
    && printf 'version=image\n' > /lab/state.txt \
    && printf 'from-lower-layer\n' > /lab/keep.txt
CMD ["sleep", "3600"]
```

Run from the parent directory containing `cow07-lab/`:

```bash
docker build -t local/cow07-lab:1.0 ./cow07-lab
docker image inspect local/cow07-lab:1.0 \
  --format '{{.Id}}'
docker image history local/cow07-lab:1.0
```

`/lab/state.txt` and `/lab/keep.txt` are created during the build step, becoming part of the image's content. `CMD` only selects the default process when running the image and does not add another copy of the files.

### 3.2. Run Two Containers from the Same Image

```bash
docker run -d --name cow07-a local/cow07-lab:1.0
docker run -d --name cow07-b local/cow07-lab:1.0

docker exec cow07-a cat /lab/state.txt
docker exec cow07-b cat /lab/state.txt
```

Both are expected to print `version=image`. Each container gets its own writable layer even though the image is shared.

### 3.3. Modify an Existing File, Create a New File, Delete an Existing File

```bash
# Modify an existing file in the image: copy-up if using OverlayFS.
docker exec cow07-a sh -c \
  'printf "version=container-a\n" > /lab/state.txt'

# Create a file not in the image.
docker exec cow07-a sh -c \
  'printf "created-at-runtime\n" > /lab/new.txt'

# Delete a file from the image in container A's view.
docker exec cow07-a rm /lab/keep.txt

# Observe changes in the writable layer.
docker diff cow07-a

# B still reads the original data.
docker exec cow07-b cat /lab/state.txt
docker exec cow07-b cat /lab/keep.txt
```

`docker diff cow07-a` output may contain entries such as:

```text
C /lab
C /lab/state.txt
A /lab/new.txt
D /lab/keep.txt
```

`C` = changed, `A` = added, `D` = deleted. Ordering and extra lines can vary by runtime/image. Here `D` indicates the entry is no longer in container A's **merged view**; it does not prove the file was physically deleted from the image or registry.

### 3.4. Restart Differs from Recreate

```bash
# Restart exact container A: upper layer remains.
docker restart cow07-a
docker exec cow07-a cat /lab/state.txt
docker exec cow07-a sh -c 'test ! -e /lab/keep.txt && echo hidden'

# Remove A and create a new container from the old image.
docker stop cow07-a
docker rm cow07-a
docker run -d --name cow07-a local/cow07-lab:1.0
docker exec cow07-a cat /lab/state.txt
docker exec cow07-a cat /lab/keep.txt

# Clean up only the two demo containers; keep the image if still needed for the lesson.
docker stop cow07-a cow07-b
docker rm cow07-a cow07-b
```

Expected: after `docker restart`, A still prints `version=container-a` and `keep.txt` remains hidden. After `docker rm` and recreation, A reverts to `version=image` and sees `keep.txt` again; B never receives A's private edits.

**Why?** `restart` keeps the same container object along with its writable layer; `rm` destroys the object and its writable layer. This is the core difference when `docker compose up` recreates containers or when deployment systems replace instances on another host.

### 3.5. Inspect Size Without Over-Inferring

```bash
docker ps --size
docker system df
docker system df -v
docker image history local/cow07-lab:1.0
```

`docker ps --size` can display a container's writable layer size and virtual size. `docker system df -v` helps observe how Docker accounts for image sharing and build cache. These metrics **do not replace** measuring actual bytes written during copy-up, because image compression, filesystem metadata, caching, deduplication, sparse files, and storage drivers cause measurements to differ.

To demonstrate the copy-up cost of a large file, you can build another lab image containing a data file of several tens of MiB and measure the difference before/after writing. Do not run such an experiment in production; do not use the writable layer as a place to frequently update a large data file merely because the operation seems convenient.

## 4. When a Path Is Mounted, Image Copy-on-Write Does Not Govern Writes

A common misconception is "every file in a container lives in the writable layer." In reality, when Docker mounts a volume or host directory at a path, operations at that path go to **the mount source**. They are not simply modifying a copied-up version of a file in the image.

| Write Location | Copy-Up from Image on Write? | After Removing Container |
| --- | --- | --- |
| Lower layer file in container's root filesystem | Usually yes on first edit under OverlayFS | Upper layer changes are deleted |
| Newly created file in writable layer | No old file to copy | New file is deleted with the container |
| **Named volume** | Write path uses volume, not upper layer | Volume usually persists |
| **Bind mount** | Writes directly to host data per permissions/mount | File on host persists |
| **`tmpfs`** | Writes to in-memory filesystem | Data is lost when unmounted/container stops |

Volume lifecycles have dedicated deletion options: `docker rm -v` can remove associated anonymous volumes, but does not automatically remove named volumes; `docker compose down -v` can remove named volumes declared in the project. Therefore, inspect the exact command and volume type rather than concluding from a generic "remove container" phrase.

### 4.1. Verifying Named Volume Independence from Upper Layer

Example continuing with the `local/cow07-lab:1.0` image built in Section 3:

```bash
docker volume create cow07-data

# Short-lived container; file is written to the named volume.
docker run --rm \
  --mount type=volume,source=cow07-data,target=/data \
  local/cow07-lab:1.0 \
  sh -c 'printf "stored-in-volume\n" > /data/value.txt'

# New container can still read the file.
docker run --rm \
  --mount type=volume,source=cow07-data,target=/data,readonly \
  local/cow07-lab:1.0 cat /data/value.txt

docker volume inspect cow07-data
```

Expected output is `stored-in-volume`. Using `--rm` automatically removes **the short-lived container**, not the named volume. Once confirmed you no longer need the demo data:

```bash
docker volume rm cow07-data
```

The last command deletes the demo volume and its contents; never run it on a pre-existing volume or a real project's volume.

If a volume is mounted over a path containing files in the image, the image data at that path may be **obscured** while mounted. For a new named volume, Docker may copy existing container data at that path into the volume upon initialization according to mount rules. Do not rely on this behavior as a controlled backup or migration mechanism.

### 4.2. Bind Mounts Tied to the Host

In a Linux host Bash shell:

```bash
mkdir -p ./cow07-host-output

docker run --rm \
  --mount "type=bind,source=$(pwd)/cow07-host-output,target=/output" \
  local/cow07-lab:1.0 \
  sh -c 'printf "file-on-host\n" > /output/report.txt'

cat ./cow07-host-output/report.txt
```

`report.txt` remains on the host after the `--rm` container is cleaned up. Created files may carry the container process's UID/GID and are subject to user namespace/host filesystem policies; verify permissions before sharing this directory with other applications.

If the same path is mounted `readonly`, the application cannot write through that mount under the enforced permissions. However, a read-only mount does not mean data is encrypted, backed up, or access-controlled for reading.

### 4.3. `tmpfs` and Ephemeral Data

```bash
docker run --rm \
  --tmpfs /tmp:rw,nosuid,size=16m \
  local/cow07-lab:1.0 \
  sh -c 'echo temporary > /tmp/demo.txt && cat /tmp/demo.txt'
```

Here the file is not saved to the image/container writable layer; it resides in `tmpfs` provisioned at `/tmp`. When the container exits and `tmpfs` is unmounted, the temporary data disappears. `tmpfs` consumes memory resources (and may be affected by swap depending on platform), so cap its size and weigh out-of-memory risks.

### 4.4. How to Determine Where a File Resides

```bash
docker inspect --format '{{json .Mounts}}' <container-id>
docker diff <container-id>
docker volume ls
docker volume inspect <volume-name>
```

If a path has its own mount, inspect **mount source, mount type, and read/write mode**; `docker diff` does not reflect all changed content inside volumes or bind mounts. When investigating a "disappeared" file, check whether the path is obscured by a mount before concluding Docker deleted the data.

## 5. Image Layers in Dockerfiles Differ from Runtime Writable Layers

At build time, a Dockerfile generally creates a new content snapshot/layer when a step alters the filesystem. BuildKit has its own caching and optimizations, so **not every Dockerfile instruction creates a new filesystem layer in a one-to-one relationship**; for instance, metadata instructions can alter image config without adding filesystem data.

Each layer created by a build step does not modify the content of lower layers. If a later step **replaces or deletes** a file from an earlier step, the final image may no longer display that file, yet the data in the lower layer can still exist inside the artifact.

### 5.1. Why Doesn't `RUN rm` in a Later Layer Shrink the Image?

Illustrative Dockerfile showing an unoptimized pattern:

```dockerfile
FROM alpine:3.22
COPY large-package.tar /tmp/large-package.tar
RUN rm /tmp/large-package.tar
CMD ["sh"]
```

Assume `large-package.tar` actually exists in the build context. The `COPY` step creates content containing the file in one layer. The subsequent `RUN rm` records deletion in a new layer, but **does not rewrite the `COPY` layer**. Thus the final image hides the file in `/tmp`, while the archive can still contribute to image size and remain in older layers.

Here is a better illustrative version when you only need **processed content**, without bringing the archive into the final image:

```dockerfile
# Multi-stage example: builder processes the archive.
FROM alpine:3.22 AS builder
WORKDIR /work
COPY large-package.tar .
RUN mkdir -p /result \
    && tar -xf large-package.tar -C /result

# Take only the actually needed artifact from builder.
FROM alpine:3.22
COPY --from=builder /result/ /opt/app/
CMD ["sh"]
```

This Dockerfile is illustrative; do not extract untrusted archives in production pipelines without checking contents, file permissions, and paths. Multi-stage builds keep **the final image** limited to what is copied from the builder stage, though build cache or builder stages may still remain on the build machine per separate cache retention policies.

### 5.2. `RUN` in One Layer to Avoid Storing Unnecessary Temporary Files

With package managers, you can combine creating and cleaning temporary data **in the same `RUN` command**:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

As a result, the freshly downloaded APT metadata no longer exists in the final filesystem snapshot of that `RUN` step. Distinguish deleting temporary files within the same layer from deleting files already committed in an earlier layer: only the latter creates a hiding marker without freeing bytes from the already-committed lower layer.

### 5.3. Build Cache and Layer Ordering

BuildKit can reuse results from unchanged build steps to reduce build time. If a Dockerfile copies frequently changing source code **before** installing dependencies, dependency caching can lose effectiveness:

```dockerfile
# Illustrative example for a Node.js application.
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

The corresponding project files must exist; the example focuses on instruction order. Copying manifests/lockfiles first and application code later helps preserve the dependency cache when only code changes. `.dockerignore` should exclude directories unnecessary for the build context such as `node_modules`, logs, local data, and secrets.

**Do not equate build cache with runtime copy-up:** cache reuses build step results; copy-up is how the filesystem handles a **running** container modifying a file originating from lower image layers. Both mechanisms involve layers, yet occur at different times for different purposes.

## 6. Performance and Capacity Impacts

Shared layers make starting multiple containers from one image faster and more space-efficient than copying the entire filesystem for each instance. However, writes to data in lower layers can incur copy-up overhead, especially for large files.

| Access Pattern | Typical Impact | Design Choice |
| --- | --- | --- |
| Many replicas only reading binaries/configs | Leverages shared image layers and cache | Keep artifacts immutable; build once, run anywhere |
| Editing a few bytes in a very large lower file | May copy-up entire file, increasing I/O and upper size | Put frequently written state into appropriate volumes/storage |
| Continuous log writes to root filesystem | Writable layer/log storage grows, tied to container lifecycle | Emit to stdout/stderr, set log limits, centralize logging |
| Editing config files via `docker exec` | Creates single-instance drift | Update config source and recreate/reload in controlled way |
| Deleting files in a later Dockerfile layer | Hides file while lower bytes can persist | Multi-stage builds or avoid adding temporary files to final image |
| Creating/deleting many small files | Consumes metadata/inodes and can raise I/O latency | Design caching/`tmpfs`/volumes; measure filesystem metrics |

If an image contains a large ML model or database file that must be updated frequently, make an explicit **storage and data lifecycle** decision rather than defaulting to editing a file baked into the image. For business data, named volumes or external storage services decouple data from container recreation; however, they still require backups, access controls, recovery plans, and concurrency policies when multiple containers access them.

### 6.1. Measuring the Right Kind of Storage

```bash
docker image ls
docker image history <image:tag>
docker ps --size
docker system df
docker system df -v

# Check filesystem and inodes on Linux host:
df -h
df -i
```

No single figure in those commands represents **the complete sum** of image layers, writable layers, build cache, logs, named volumes, and all external storage under one unified definition. `docker ps --size` and `docker system df` follow conventions for shared/unique size and may omit mounted volumes, remote storage data, or other filesystem overhead. When making capacity decisions, cross-check host and storage backend metrics.

### 6.2. Copy-on-Write Does Not Enforce Resource Quotas

CoW only changes how data is organized; it sets no ceiling on disk, CPU, or RAM. An application can write to its upper layer until host disk space or inodes are exhausted. `--memory` and `--cpus` limit other resources and do not automatically enforce writable layer disk quotas across all hosts/storage drivers. Docker storage-size limits depend on driver and filesystem; verify support rather than assuming a quota configuration unsupported by the platform.

## 7. How Does Copy-on-Write Relate to Security?

### 7.1. Immutable Image Layers Do Not Mean Tamper-Proof Containers

If a container runs with a writable root filesystem, a process with sufficient privileges can still modify configuration files or binaries within **the container's view**. CoW protects the immutability of **lower layers**, not preventing a compromised process from altering files in the upper layer, volumes, or bind mounts.

Commonly combined defense layers:

- Run processes as an unprivileged user, drop Linux capabilities, and avoid `privileged`.
- Use a read-only root filesystem when the application supports it, granting only specific writable paths.
- Restrict permissions and scopes of volumes/bind mounts; isolate sensitive data from untrusted containers.
- Update images, monitor CVEs, control registry sources, record digests, and sign/verify artifacts as needed.
- Protect the Docker socket; anyone allowed to control a rootful daemon holds highly sensitive privileges over the host.

### 7.2. Deleting Secrets in a New Layer Does Not Remove Secrets from Old Layers

**Anti-pattern to avoid:**

```dockerfile
# DO NOT do this with real sensitive data.
FROM alpine:3.22
COPY credentials.env /tmp/credentials.env
RUN rm /tmp/credentials.env
```

`credentials.env` enters one layer and is hidden in a later layer; it can still be recovered from the image's layer contents. Similarly, secrets passed via `ARG`/`ENV` or printed to build logs can leak through metadata, history, or CI systems. Never treat `rm` in a Dockerfile or container as a secure erasure method for published artifacts.

For secrets needed during build, BuildKit supports secret mounts scoped to **the execution of a single build step**:

```dockerfile
# syntax=docker/dockerfile:1
# Illustrative snippet in a build stage that already has the package client installed.
RUN --mount=type=secret,id=repo_auth,required=true \
    some-package-client --auth-file /run/secrets/repo_auth fetch
```

`some-package-client` is a placeholder to be replaced with an actual tool. Secret mounts help keep secrets out of Dockerfile layers via mount provisioning, though malicious build scripts could still intentionally write secrets to outputs/logs. Combine with CI access controls, `.dockerignore`, Dockerfile review, and artifact monitoring.

### 7.3. `docker commit` Is Not an Audited Release Method

`docker commit` can create an image from a container's filesystem changes, yet **excludes data inside mounted volumes**. It produces no Dockerfile and no clear build history for manually applied changes. The resulting artifact can retain unverified binaries or secrets accidentally written into the writable layer.

In real operations, edit the Dockerfile/source, build through a pipeline, test, and record provenance. Only use `docker commit` under controlled investigation/snapshot workflows when truly necessary, never as a substitute for application version control.

## 8. Running with a Read-Only Root Filesystem: Restricting Upper Layer Writes

Docker provides the `--read-only` option to run a container with a **read-only root filesystem**. This blocks direct writes to paths belonging solely to the merged root filesystem, even if Docker maintains a physical writable layer at the container management tier. However, separately provisioned mounts still obey **their own** read/write permissions.

Test with the image from Section 3:

```bash
# Expected to fail: cannot write to /lab/state.txt.
docker run --rm --read-only \
  local/cow07-lab:1.0 \
  sh -c 'printf "attempt\n" > /lab/state.txt'
```

During shell redirection, you should receive an error like `Read-only file system` and a non-zero exit code. Do not conclude files in the image are corrupted; this mechanism intentionally denies writes.

To allow temporary file writes while still restricting root filesystem modifications:

```bash
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,size=16m \
  local/cow07-lab:1.0 \
  sh -c 'echo runtime > /tmp/session.txt && cat /tmp/session.txt'
```

Applications with persistent data should use explicitly provisioned volumes or external storage rather than disabling `--read-only` just to write a database into the upper layer.

### 8.1. Declaring in Docker Compose

Example `compose.yaml` for a demo service that needs no writes outside `/tmp` and `/data`:

```yaml
services:
  lab:
    image: local/cow07-lab:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,size=16m
    volumes:
      - labdata:/data
    command: ["sh", "-c", "echo initialized > /tmp/start.txt; sleep 3600"]

volumes:
  labdata: {}
```

`read_only: true` protects the merged root filesystem from regular writes, while the named volume `labdata` remains writable as a separate mount. When the application does not need to write to a volume, declare `:ro` or `read_only: true` on each mount accordingly.

This configuration illustrates write boundaries and is **not yet a production service**: you still need a non-root user, healthchecks, resource limits, logging, secrets, and backups per real requirements. Some images need to write to `/run`, `/var/cache`, or other paths at startup; measure and grant exact writable regions if adopting a read-only root filesystem.

### 8.2. A Read-Only Root Filesystem Alone Does Not Make a Container Secure

`--read-only` does not strip privileges from a rootful Docker daemon, does not restrict networking, and does not block writes to granted bind mounts/volumes. Nor does it encrypt data. If a process has elevated privileges or access to the Docker socket, those privileges must still be managed independently.

When encountering file-write errors, distinguish three cases:

| Message or Behavior | Likelihood to Check | How to Verify |
| --- | --- | --- |
| `Read-only file system` | `--read-only` root filesystem or `ro` mount | `docker inspect` `ReadonlyRootfs` and `.Mounts` |
| `Permission denied` | UID/GID, mode bits, ACLs, security policy | Runtime user, file permissions, and mounts |
| `No space left on device` | Disk, inode, quota, or `tmpfs` capacity exhausted | `df -h`, `df -i`, volume/host metrics |

Never resolve these errors by defaulting to `chmod 777` or `--privileged`; first identify the data path, ownership, intended writability, and least-privilege permissions.

## 9. Distinguishing Runtime Copy-on-Write from Easily Confused Mechanisms

The phrase "copy-on-write" appears across multiple system layers; they share conceptual roots yet are not identical:

| Mechanism | Context | What Is Shared / Written |
| --- | --- | --- |
| **OverlayFS copy-up** | Container modifies merged filesystem | Files/metadata promoted from lower to upper |
| **BuildKit build cache** | Dockerfile build | Build step results, layers/snapshots, and cache |
| **Filesystem reflink/snapshot CoW** | Btrfs, ZFS, or supporting filesystems | Extents/blocks or snapshots at the filesystem level |
| **Memory copy-on-write** | `fork()` and kernel memory page management | Memory pages shared until written |
| **Database MVCC** | Database concurrency control | Logical versions of rows/transactional data |

Do not apply OverlayFS's "whole-file copy-up" statement directly to Btrfs, ZFS, or `fork()` memory pages: mechanisms and copy units differ. When optimizing performance, determine the exact **storage driver/snapshotter, filesystem type, and workload pattern** running.

You can inspect an overview via:

```bash
docker info --format '{{.Driver}}'
docker info
docker version
```

In newer Engine versions/configurations, the containerd image store and snapshotters can alter internal layout; therefore, never rely on a host directory being named `overlay2` to conclude Docker is operating properly.

## 10. Common Scenarios and Troubleshooting

| Symptom | Possible Explanation | Direction to Check |
| --- | --- | --- |
| Edited `config.yml` via `docker exec` and change persists after restart | Restarting the same container keeps the upper layer | Check container ID, `docker diff`, and mounts |
| After deploy/recreate, file reverts to old version | Old upper layer deleted; image still holds original version | Verify image ID/digest, `docker inspect`, Compose config |
| `rm` a large file yet image size stays high | Whiteout hides lower layer; old bytes remain in artifact | `docker image history`, build stages, and image size |
| `docker diff` does not show newly written files | Path is on a volume/bind mount | Inspect `docker inspect ... .Mounts` |
| Mounting a volume made existing files "disappear" | Mount obscures image content at the mount target | Check mount path and source content |
| Same image yet two containers have different files | Each container has its own upper layer; mounts/env may differ | Compare ID/digest, `docker diff`, and mounts |
| First write to a large file causes high I/O | OverlayFS copy-up of file from lower to upper | Measure disk I/O; direct frequent writes to an appropriate volume |
| Cannot write to `/tmp` | Read-only root filesystem or mismatched permissions | `ReadonlyRootfs`, `tmpfs` mount, UID/GID |
| `Permission denied` even though file comes from image | File/process permissions, user namespace, or security policy | `id`, file mode, Docker user, SELinux/AppArmor |
| Deleted container yet disk is still full | Images, volumes, build cache, or other logs/storage remain | `docker system df -v`, `df -h`, `df -i` |
| Secret file deleted yet still found inside image | Secret remains in an earlier build layer | Check build source, rotate token, rebuild, and revoke leaked artifact |
| Rebuilt image yet container still runs old code | Container was not recreated or uses old image/tag | Check `docker compose up --build`, container image ID |

### 10.1. Troubleshooting Workflow When "Modified File Disappears"

```mermaid
flowchart TD
    A["Modified file in container<br/>no longer matches expectations"] --> B{"Did Container ID<br/>change?"}
    B -- "Yes" --> C["Likely recreated:<br/>old upper layer was not carried over"]
    B -- "No" --> D{"Is the path mounted?"}
    C --> E["Check image digest,<br/>Dockerfile, Compose, and config source"]
    D -- "Yes" --> F["Check volume/bind mount,<br/>paths, and permissions"]
    D -- "No" --> G["Check docker diff,<br/>whether app overwrote file"]
    E --> H["Move changes into<br/>managed source"]
    F --> H
    G --> H
```

A startup process can also overwrite a config file from a template at launch, so do not assume every "reverted file" case is caused by CoW. Cross-check startup logs, entrypoint scripts, mounts, and edit timestamps.

### 10.2. When an Image Is Abnormally Large

Inspect `COPY`, `ADD`, `RUN`, and build stages:

```bash
docker image history --no-trunc <image:tag>
docker image inspect <image:tag>
docker system df -v
```

Instructions that replace/delete in later layers can obscure content without reducing bytes of earlier layers. Use multi-stage builds, `.dockerignore`, sensible caching structure, and artifact checks. `docker image history` is not a full component or secret audit tool; supplement with SBOM/image scanning per policy.

### 10.3. When Host Storage Fills Up

First pinpoint exactly where disk usage is growing: writable layers, unused images, build cache, container logs, volumes, or non-Docker data. Commands like `docker system prune -a --volumes` have a broad scope and can delete artifacts/data applications still need. Never use host-wide pruning as a "universal fix" before inventorying and having a recovery plan.

For systems holding business data, configure alerts when disk usage/inodes cross thresholds, cap logs, and manage backups. Copy-on-write does not replace disk observability or capacity planning.

## 11. Applied Exercises and Verification Criteria

### Exercise A — Predict Before Running

Suppose an image has `/lab/state.txt` containing `version=image`. Container X is created from that image and edited to `version=x`. Container Y is created after X from **the same image ID**. Answer:

1. What value does X read immediately after editing?
2. What value does Y read?
3. After `docker restart X`, what value does X read?
4. If you run `docker rm X`, then create a new container X from the same image, what is the value?
5. If `/lab` is backed by a named volume instead, how might the answers differ?

**Cross-check:** X sees the new value in its upper layer, Y sees the image's version, `restart` retains the upper layer, and recreating from the image restores the original version. When a volume is mounted at `/lab`, contents can come from the volume and follow the volume's lifecycle; inspect actual data rather than predicting from the image alone.

### Exercise B — Explain `docker diff`

After editing, adding, and deleting files as in Section 3, `docker diff` shows:

```text
C /lab/state.txt
A /lab/new.txt
D /lab/keep.txt
```

Describe the corresponding operations and explain why the output does not mean the image was modified. Next, mount a named volume at `/data`, create `/data/test.txt`, and observe why `docker diff` may not display files inside that volume.

### Exercise C — Fix a Dockerfile to Reduce Image Size

A project currently runs:

```dockerfile
FROM alpine:3.22
COPY build-cache.tar /tmp/build-cache.tar
RUN tar -xf /tmp/build-cache.tar -C /opt/app
RUN rm /tmp/build-cache.tar
```

Explain why the archive file can still occupy space in the image layers, then propose using a multi-stage build or structuring temporary file generation/deletion within the same build stage/layer to deliver only needed runtime artifacts to the final image. Verify content correctness, not merely file size comparisons.

### Exercise D — Design Least-Privilege Execution with Persistent Data

An API must read immutable binaries and config, write temporary files to `/tmp`, and write uploads to `/data/uploads`. Propose:

- What should the image contain, and how should it be pinned per release?
- Can `read_only: true` be enabled? Which paths need `tmpfs`/volumes?
- Which named volume or storage holds uploads; who backs it up and tests restores?
- If an operator edits a file in the writable layer, what happens when Compose recreates the service?
- What evidence proves the new configuration can be reproduced on another host without manual hotfixes?

### Self-Assessment Rubric

| Criterion | Expected Evidence |
| --- | --- |
| Understands union layers | Distinguishes lower/upper/merged and read paths |
| Understands copy-up | Explains why modifying a lower file does not alter the image |
| Understands whiteouts | Explains why deleting in a container does not remove lower bytes |
| Distinguishes restart/recreate | Experiment yields expected results for each lifecycle |
| Distinguishes mounts | Reads a named volume back via a separate container |
| Optimizes images | Fixes Dockerfile to avoid leaving temporary files in final image lower layers |
| Data safety | Chooses volumes/backups and avoids relying on writable layers |
| Artifact security | Never places secrets in layers expecting `RUN rm` to clean them up |

## 12. Principles to Remember

Copy-on-write is the foundational mechanism enabling containers to share image layers while keeping separate modification spaces. In OverlayFS-based setups, reading files from lower layers typically needs no copying; first writes can copy-up; deleting a lower file typically creates a whiteout. These behaviors explain the difference between **the filesystem seen inside a container** and **the actual content of the image**.

In operations, rely on clear boundaries: images for immutable release artifacts, writable layers for changes disposable upon container recreation, volumes/storage for persistent data, and BuildKit/Dockerfiles/Compose for reproducible deployments. For supply-chain security, inspect both earlier and later layers: a file that has "disappeared" from the final image has not necessarily disappeared from the artifact.

## References

- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): CoW mechanics and storage characteristics.
- [Docker Docs — OverlayFS storage driver](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/): lowerdir/upperdir/merged model, copy-up, and whiteouts.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layers and distinguishing storage options.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) and [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): storage lifecycles and dedicated mounts.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) and [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): organizing layers and runtime artifacts.
- [Docker Docs — Build cache optimization](https://docs.docker.com/build/cache/optimize/) and [Build secrets](https://docs.docker.com/build/building/secrets/): reusing build steps and protecting secrets.
- [Docker Docs — `docker container diff`](https://docs.docker.com/reference/cli/docker/container/diff/), [`docker image history`](https://docs.docker.com/reference/cli/docker/image/history/), [`docker system df`](https://docs.docker.com/reference/cli/docker/system/df/): tools for inspecting changes and disk usage.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--mount`, and `--tmpfs` options when creating containers.
