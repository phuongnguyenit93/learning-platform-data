# Layered Filesystem and Container Writable Layer

When running a container, Docker does not make a full copy of every file in the image. Instead, the system typically **reuses the image's read-only filesystem layers** and attaches **a dedicated writable layer per container**. The container sees a unified directory tree just like a normal filesystem, even though the underlying data may reside across different layers.

This is a key principle in the **Docker Architecture** section of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Understanding this mechanism explains why multiple containers can share one image while maintaining separate file state, why data can be lost when removing a container, and why Docker volumes, BuildKit, image optimization, and packaging security are closely connected.

## 1. From Layered Images to the Container Filesystem

### 1.1. Images Contain Immutable Layers

A Docker image provides two groups of information:

- **Filesystem layers**: filesystem changes accumulated from the base image and the build process, such as adding libraries, placing application files, and updating executables.
- **Metadata/config**: details such as default startup commands (`CMD`, `ENTRYPOINT`), environment variables, working directory, default user, and exposed ports.

Image filesystem layers are **immutable**: once an image is built, running containers from it does not directly modify the contents of those layers. A newer version of an image can reuse older layers and add or replace only the necessary ones.

For example, a Dockerfile might look like:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app && echo "ready" > /app/ready.txt
COPY server.sh /app/server.sh
ENV APP_ENV=production
CMD ["sh", "/app/server.sh"]
```

You can picture the resulting image as Alpine's layers, followed by the change creating the directory/file and the change copying `server.sh`. Configuration instructions like `ENV` or `CMD` do not necessarily create new filesystem layers. **Do not equate every Dockerfile line with a layer**: builders optimize how layers are created, some instructions only update metadata, and multi-stage builds also produce intermediate stages.

### 1.2. Containers Add a Dedicated Writable Layer

When creating a container from an image, the runtime provides the container with a unified filesystem consisting of:

1. Image layers as a **read-only base** (read-only image layers).
2. A **container-specific writable layer**, placed on top of the image layers.
3. A **merged view** (merged filesystem) that processes inside the container access via ordinary paths such as `/app/server.sh`.

```mermaid
flowchart TB
    IMG["Shared image<br/>Read-only layers L0 → L1 → L2"]
    UA["Writable layer A"]
    UB["Writable layer B"]
    MA["Merged filesystem A"]
    MB["Merged filesystem B"]
    CA["Container A processes"]
    CB["Container B processes"]
    IMG --> MA
    IMG --> MB
    UA --> MA
    UB --> MB
    MA --> CA
    MB --> CB
```

If two containers are created from the same image, they can **share base layer data on disk** while **never sharing their writable layers**. Modifying a file inside container A does not automatically modify the file inside container B, unless both intentionally share a mounted path or write to the same external storage service.

One image can spawn many containers concurrently without copying the entire base filesystem repeatedly. This helps make container creation fast and reduces duplicate disk consumption.

## 2. Layer Merging Mechanism: Reading, Creating, Modifying, and Deleting Files

Image layers are stacked in order, with upper layers able to override or obscure content from lower layers. In many Docker environments on Linux, the corresponding mechanism is implemented using **OverlayFS**; storage driver/snapshotter details can vary by Docker version and configuration.

### 2.1. Reading a File

When an application reads `/app/config.json`:

- The system searches for the visible content from top layers down to lower layers.
- If the file is not obscured, the version in the topmost matching layer is used.
- For a file present only in the image, a normal read operation **does not require copying the file into the writable layer**.

Thus, multiple containers can read the same image data without creating multiple physical copies per container.

### 2.2. Creating a New File

Suppose a process executes:

```sh
echo "hello" > /tmp/new.txt
```

If `/tmp` belongs to the normal merged root filesystem and has no volume, bind mount, or tmpfs mounted over it, the new file is created in the **container's writable layer**. Neither the original image nor other containers see that file.

### 2.3. Modifying a File Already in the Image

Suppose the image contains `/app/config.json`. When a container modifies that file, a copy-on-write implementation typically:

1. Locates the visible file in the read-only image layer.
2. **Copies up** the file into the container's writable layer on first write.
3. Modifies the copy in the writable layer; the underlying base version remains intact.
4. From that point onward, when the container reads that path, it sees the new content in the upper layer.

This is the practical meaning of **copy-on-write (CoW)**: do not copy every file when creating a container; copy only the objects being written to. For large files, copy-up can cost significant I/O and disk space even if the application only modifies a small portion. Write-heavy workloads should consider volumes or an appropriate storage type.

### 2.4. Deleting a File That Only Exists in a Lower Layer

Because image layers are immutable, running `rm` on a file originating from a read-only layer **does not actually erase bytes from the base layer**. With OverlayFS-style storage drivers, the upper layer can record a special marker called a **whiteout** to *hide* the corresponding file in lower layers. Processes inside the container see the file as gone, yet the original data remains inside the image.

Illustrative example:

| Layer | State of `/app/settings.ini` | What the Container Sees |
| --- | --- | --- |
| Lower image layer | `mode=dev` | Shadowed if overridden above |
| Higher image layer | `mode=prod` | `mode=prod` if top layer does not mask it |
| Container A writable layer | Modified to `mode=test` | `mode=test` |
| Container B writable layer | Whiteout (marked deleted) | File not found |
| Unmodified container C | No private write entry | `mode=prod` |

Beyond file whiteouts, union filesystem implementations can use mechanisms to mask lower-level directory contents. The key point to remember is that the **merged view** can differ from the raw data residing inside individual layers.

### 2.5. Technical Directories of OverlayFS

In a simple Linux example, OverlayFS uses the following concepts:

| Component | Meaning |
| --- | --- |
| `lowerdir` | Read-only base filesystem layers, which may consist of multiple stacked directories |
| `upperdir` | Where writable changes from the upper layer are stored |
| `workdir` | Internal working directory needed by OverlayFS for certain operations |
| `merged` | Path exposing the unified filesystem tree for use |

These names explain **how OverlayFS works**, not a stable storage interface for applications to edit directly. Docker may use `overlay2`, an OverlayFS-based snapshotter, or another mechanism depending on the platform. With Docker Desktop, Docker Engine runs inside a Linux VM environment, so internal paths do not necessarily reside directly on the host OS. Windows containers also use a different storage mechanism. **Do not rely on `/var/lib/docker/...` paths to manually edit layers**; interact via supported Docker CLI/API commands and mounts.

## 3. Lifecycle of the Writable Layer

The writable layer is tied to the **container's identity**, not the image tag.

| Action | What Happens to Container Writable Layer? | What Happens to the Image? |
| --- | --- | --- |
| `docker stop` | Container stops; writable layer remains while container still exists | Unchanged |
| `docker start` same container | Reuses previously written state | Unchanged |
| `docker restart` | Restarts process, keeping that container's writable layer | Unchanged |
| `docker rm` | Container's writable layer is discarded along with the container | Image persists unless explicitly removed |
| `docker run` a new container from the same image | Creates a fresh writable layer starting from the image filesystem | Unchanged |
| Rebuild image with the same tag | Produces a new image if inputs change; tag may point to the new image | Existing containers do not automatically swap their root filesystem |
| `docker commit` | Can create a new image from a container's filesystem changes | Does not automatically capture data inside mounted volumes |

**Stopping and restarting** differs from **removing and recreating**. A file written in the writable layer survives `stop/start`, but is lost on `rm`. This explains many "I saved the file, then redeployed and lost my data" incidents.

If a container is started with `--rm`, Docker automatically deletes the container after it stops, so its writable layer is deleted as well. Mounted named volumes have their own lifecycle and normally persist after container removal; anonymous volumes attached with `--rm` follow distinct cleanup rules that should be noted.

## 4. Hands-On: Observing a Container's Writable Layer

The example below requires a running Docker Engine, a terminal with the `docker` command, and ability to pull `alpine:3.21` if not cached. Commands run only inside practice containers; no private registry is needed.

### Step 1. Create a Test Image

Create a new directory and save a `Dockerfile` with:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /demo \
    && printf 'value from image\n' > /demo/state.txt
CMD ["sh", "-c", "sleep 3600"]
```

From the directory containing the Dockerfile:

```bash
docker build -t layer-demo:1.0 .
docker image history layer-demo:1.0
```

The `layer-demo:1.0` image contains `/demo/state.txt` with the line `value from image`. `docker image history` shows the history of image build steps, though you should not assume every history line corresponds to a separate filesystem layer.

### Step 2. Create a Container and Modify Files

```bash
docker run -d --name layer-one layer-demo:1.0
docker exec layer-one cat /demo/state.txt
docker exec layer-one sh -c "printf 'value added by container\n' >> /demo/state.txt"
docker exec layer-one sh -c "printf 'new file\n' > /tmp/created.txt"
docker exec layer-one cat /demo/state.txt
docker diff layer-one
```

Before modification, `cat /demo/state.txt` is expected to print:

```text
value from image
```

After modification:

```text
value from image
value added by container
```

In `docker diff layer-one`, you typically see entries such as:

```text
C /demo/state.txt
A /tmp/created.txt
```

Here `A` means added, `C` means changed, and `D` means deleted. Actual output may include additional paths created by processes or the runtime. `docker diff` compares changes in the container's filesystem against the base image; it does not list changes inside mounted volume data.

### Step 3. Stop and Restart the Exact Same Container

```bash
docker stop layer-one
docker start layer-one
docker exec layer-one cat /tmp/created.txt
```

`/tmp/created.txt` still exists because the container has not been deleted. Here `/tmp` sits inside the regular writable layer because the example did not mount a tmpfs or volume at that path.

### Step 4. Remove the Old Container and Create a New Container

```bash
docker rm -f layer-one
docker run -d --name layer-two layer-demo:1.0
docker exec layer-two cat /demo/state.txt
docker exec layer-two sh -c "test ! -e /tmp/created.txt && echo 'Old container file does not exist'"
```

Container `layer-two` sees the original line from the image again, without the line appended in `layer-one`. It also lacks `/tmp/created.txt`. The reason is not that Docker "reset the image", but because the new container gets a **fresh writable layer** while the base image remained unmodified.

Clean up:

```bash
docker rm -f layer-two
docker image rm layer-demo:1.0
```

If removing the image reports it is still referenced by another container, check the related containers before deleting. You do not need to remove the Alpine base image since Docker can reuse it in other builds.

## 5. How Volumes, Bind Mounts, and tmpfs Differ from the Writable Layer

The container writable layer suits short-lived process changes. For business data that must survive container replacement, Docker supports mount types. **Mounts provide a storage location separate from the default writable layer**.

| Storage Type | Where Data Lives | Lifecycle and Suitable Use Cases |
| --- | --- | --- |
| **Writable container layer** | Writable portion of the container's merged filesystem | Tied to container; fits temporary data and minor changes |
| **Named volume** | Storage area managed by Docker | Can outlive container deletion; fits persistent application data |
| **Bind mount** | A specified path from the host filesystem (or shared with the VM by Docker Desktop) | Fits source code in development, host config files, or data owned outside Docker |
| **tmpfs mount** | Temporary in-memory storage via OS/runtime mechanisms | Data does not survive container stop; useful for sensitive transient data or fast I/O |

When mounting a volume or bind mount at `/data`, reads and writes in `/data` go to the mounted target **instead of** the root filesystem's writable layer. If the image previously had files in `/data`, that underlying content can be masked by the mount inside the container. With a **new, empty named volume**, Docker by default may copy pre-existing files from the image's target directory into the volume upon initialization, unless configured not to; bind mounts do not perform this automatic step.

### Example: Data Surviving Container Replacement

```bash
docker volume create demo-store

docker run --rm -v demo-store:/data alpine:3.21 sh -c "echo data_to_keep > /data/note.txt"

docker run --rm -v demo-store:/data alpine:3.21 cat /data/note.txt

docker volume rm demo-store
```

The read command in the second container prints `data_to_keep`, because both containers share the **named volume** `demo-store`. Both lab containers are deleted via `--rm`, yet the volume persists until deleted by the final command.

For databases, message brokers, or apps storing uploaded files, keep durable data in volumes or appropriate storage services. Putting a database in the writable layer creates difficulties for performance, backups, recovery, and upgrades. A volume by itself is **not a backup**: you still need backup, restore, and access control policies.

## 6. Why Layers Affect Image Size and Performance

### 6.1. Sharing Common Layers and Build Cache

Two images can share identical layers, such as the same base image and dependencies. Docker/BuildKit can leverage caching to avoid re-running every build step. When pushing/pulling through a registry, existing layer data can also be reused.

Example of an app with rarely changing dependencies and frequently changing source code:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Copying `package*.json` and installing dependencies before copying the rest of the source allows the builder to reuse dependency installation results if the manifest/lockfile and cache-affecting factors have not changed. In real projects, ensure an appropriate lockfile is present and verify package installation behavior, Node version, and app execution permissions. BuildKit also supports cache mounts to speed up dependency downloads; **a build-time cache mount does not become a layer in the final image**.

### 6.2. Deleting in a Later Layer Does Not Undo an Earlier Layer

Consider this illustrative Dockerfile:

```dockerfile
FROM alpine:3.21
COPY temporary.zip /tmp/temporary.zip
RUN rm /tmp/temporary.zip
```

In the merged filesystem of the final image, `temporary.zip` may no longer be visible. Yet its contents **were already committed to the layer in the `COPY` step** and are not automatically stripped from prior layer blobs. Consequently:

- Deleting a file in a later build step **does not guarantee a smaller image**.
- Deleting passwords, tokens, or private keys in a later layer **does not eliminate exposure risk** from earlier layers.
- To prevent files from appearing in the final image, avoid putting them into the image in the first place—use multi-stage builds, `.dockerignore`, and BuildKit secret mechanisms when secrets are needed during the build.

For temporary files created and deleted within the **same `RUN` instruction**, the resulting layer normally does not contain them; however, this is still not an appropriate way to handle secrets. Build-time secrets should be passed via `RUN --mount=type=secret` or an equivalent secure mechanism to avoid leaking into images, logs, or caches.

### 6.3. Copy-Up Has Overhead and the Writable Layer Does Not Fit Every Workload

When an application modifies a large file originating from the image, copy-up can force the system to copy a large amount of data before applying changes. If a container continuously writes logs, caches, or business data to the writable layer:

- Writable layer usage can grow rapidly, filling Docker's storage area.
- Performance may suffer for workloads with many small or concurrent updates.
- When the container is replaced, data not moved to durable storage can be lost.

Good practice is to **write application logs to stdout/stderr** so logging drivers or monitoring systems collect them; use volumes/bind mounts for data that must persist; and limit and monitor disk usage per environment. Logs collected by Docker from stdout/stderr typically have storage separate from the container's writable root filesystem, so do not equate all log files with image/writable layers.

Useful inspection commands:

```bash
docker image ls
docker image history layer-demo:1.0
docker system df -v
docker ps --size
docker diff <container-name>
docker inspect <container-name>
```

`docker system df -v` gives an overview of disk usage for Docker-managed images/containers/volumes. `docker ps --size` reports container filesystem size statistics, though it has limitations and does not substitute for monitoring total storage, volumes, logs, or metadata overhead. `docker diff` shows paths added/changed/deleted in the container's writable layer; `docker inspect` exposes mount configurations and platform-dependent storage metadata.

## 7. Security and Operational Impact of the Writable Layer

**A container's writable layer is not an absolute security boundary**, nor is it a data encryption mechanism. Containers still depend on how Docker Engine, the kernel, namespaces, cgroups, seccomp, Linux capabilities, user namespaces, and mounts are configured.

Practical distinctions to make:

- **Image immutability** does not mean a running container is immutable: processes can still modify the filesystem within permitted boundaries.
- **Host mounts** can grant read/write access to host data; restrict user permissions, paths, and read-only mode where suitable.
- **Secrets in image layers** can still be recovered from artifacts or caches even if masked by a newer layer; never use image layers to store secrets.
- **Apps doing temporary writes** can run well with a read-only root filesystem if required writable paths are provided via tmpfs/volumes, though writable directories such as `/tmp`, caches, and PID files must be checked.
- **Removing and recreating containers** normally loses writable layer data; deployment pipelines and Compose files must explicitly define volumes and backup policies.

You can test a container with a read-only root filesystem:

```bash
docker run --rm --read-only --tmpfs /tmp alpine:3.21 sh -c "echo ok > /tmp/test.txt && cat /tmp/test.txt"
```

This command works because `/tmp` is mounted via tmpfs and remains writable, while the default root filesystem is restricted to read-only mode. Other mounts still depend on their own permissions and settings. `tmpfs` is not intended for long-term data persistence.

For production operations, view images as reusable artifacts, containers as replaceable instances, and valuable data as requiring dedicated storage and recovery mechanisms. This is the basis for designing services with Docker Compose, deploying via CI/CD, controlling resources, and troubleshooting reliably.

## 8. Diagnosing Confusing Layer Symptoms

| Symptom | Likely Layer-Related Cause | How to Check |
| --- | --- | --- |
| "Edited file in container A, container B still sees old version" | Two containers have separate writable layers | Run `docker diff` on each container; inspect mounts with `docker inspect` |
| "Restart keeps the file, recreate loses it" | `restart` preserves the layer; `rm` deletes the writable layer | Check container ID before/after, `docker volume ls` |
| "Ran `rm` in Dockerfile yet image is still huge" | File remains in an earlier layer inside the image | Inspect Dockerfile and `docker image history` |
| "Copied file into image, ran again, and saw different content" | Writable layer or mount obscures the image version | `docker diff`, `docker inspect` `Mounts` section |
| "Wrote data to `/data` yet `docker diff` does not list it" | `/data` may be a volume/bind mount, writing outside the writable layer | `docker inspect` `Mounts` section |
| "Writing to a large file in container spikes disk usage suddenly" | CoW may copy-up a file from a lower layer to the upper layer | Check write path and consider using a volume |
| "Built new image yet running container still runs old code" | Current container remains attached to filesystem created from image at launch | Check image ID, digest, and container recreation workflow |
| "Cannot find `upperdir` on Windows/macOS" | Docker Desktop manages data inside a Linux VM or uses another backend | Use Docker CLI/API rather than hunting internal directories directly |

### Self-Check Questions

1. **Why does launching ten containers from one image usually not require ten full copies of the image?** Because base filesystem layers can be reused; each container only gets its own writable layer and runtime resources.
2. **Does deleting an original file inside a container delete it from the image?** No. The container typically masks the file via metadata/upper layer, while the base image remains immutable.
3. **Does modifying a file inside a container and running `docker stop`/`docker start` lose the changes?** Normally no, provided it is the exact same container and the file resides in the writable layer tied to that container's lifecycle.
4. **If you want database data to survive container deletion, where should it be stored?** A volume, bind mount, or persistent storage service with backup/restore policies; do not rely on the container's writable layer.
5. **Why is `COPY secret.txt` followed by `RUN rm secret.txt` still dangerous?** The secret can remain in the layer containing the `COPY` step, even though the merged filesystem of the final image no longer shows the file.
6. **Which command shows files added/modified/deleted in the writable layer?** `docker diff <container>`. Changes inside mounted volumes are not reported as writable layer changes here.

**Remember the relationships:** An **image** consists of **read-only** filesystem layers and metadata; when **Docker Engine** creates a container, it provides a **dedicated writable layer** and a **merged filesystem**. **Copy-on-write** explains modifying files without mutating the image; **whiteouts** explain hiding deleted files while earlier layer data remains. **Volumes/bind mounts/tmpfs** determine alternate paths for written data, directly affecting performance, security, and state persistence across deployments.
