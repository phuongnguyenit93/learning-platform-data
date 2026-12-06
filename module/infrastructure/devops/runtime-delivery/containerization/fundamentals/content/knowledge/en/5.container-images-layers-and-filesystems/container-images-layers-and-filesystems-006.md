# Container Image Structure, Layers, and Filesystems

## Filesystem Merging Mechanisms and Copy-on-Write Principles

Container images are typically stored as multiple immutable filesystem layers. When launching a container, the container engine must present those layers as a unified directory tree so the application sees a familiar root filesystem. On Linux, a common implementation is OverlayFS: a filesystem that merges multiple directories into a single mount point, with read-only layers below and a dedicated writable layer on top.

OverlayFS uses the **copy-on-write (CoW)** principle. Data in base layers is shared and never modified directly. When a process writes to a file that exists only in a base layer, the system copies that file to the writable layer and applies the changes to the copy. When a process deletes a base file, the writable layer records a deletion marker so the file no longer appears in the merged tree. As a result, the base image stays immutable, multiple containers can share base layers, and each container keeps its own isolated change area.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how images package applications, how runtimes create containers, and how filesystems, storage, resources, and security participate in the deployment lifecycle. Understanding filesystem merging and CoW explains why containers launched from the same image can have different file contents, why a first write can take longer, and why important data must live on volumes or storage independent of the container's writable layer.

### 1. From Image Layers to a Root Filesystem

An image consists of stacked filesystem layers. Each layer typically describes a delta from the previous state: adding files, changing file contents, or deleting paths. The image manifest references the layers, while the image configuration holds metadata such as the launch command, default environment variables, working directory, and other settings.

For example, an application image might be built through these steps:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache ca-certificates
WORKDIR /app
COPY service /app/service
COPY config/default.yml /app/config/default.yml
ENTRYPOINT ["/app/service"]
```

The build process produces layers corresponding to the base filesystem, certificate packages, binary, and configuration file. Instructions like `WORKDIR` or `ENTRYPOINT` primarily update image metadata; not every Dockerfile instruction creates a filesystem layer. When the container runs, the runtime combines the filesystem layers to present a unified `/` view.

Key distinctions:

- **Image layer:** immutable filesystem segment stored in the image and shareable across multiple images/containers.
- **Image configuration:** metadata describing how to run the image; distinct from a filesystem layer.
- **Container writable layer:** dedicated writable region added at container creation, holding changes for that container.
- **Merged filesystem:** unified view accessed by the container process through its root filesystem.

```mermaid
flowchart TB
    P[Container process] --> M[merged: visible filesystem tree]
    M --> U[upperdir: writable layer]
    M --> L1[lowerdir: newer image layer]
    L1 --> L2[lowerdir: older image layer]
    L2 --> L3[lowerdir: base layer]
```

The diagram illustrates the general OverlayFS model. Layer priority is determined at mount time; a path recorded in an upper layer obscures the corresponding path in lower layers. Physical layout may vary depending on the engine and storage backend, but the merging principle remains delivering a single directory tree from multiple sources.

### 2. OverlayFS: lowerdir, upperdir, workdir, and merged

OverlayFS is a union filesystem in Linux. It combines one or more read-only directories called *lower layers* with at most one writable directory called the *upper layer*. The unified directory is mounted at the *merged mount point*.

| Component | Role | Characteristics |
|---|---|---|
| `lowerdir` | Holds base filesystem layers | Can have multiple lower layers; typically read-only and shared |
| `upperdir` | Stores new files, copied-up files, metadata, and deletion markers | The container's writable layer; changes are stored here |
| `workdir` | Internal OverlayFS workspace | Must be on the same filesystem as `upperdir`; not for application data |
| `merged` | Mount point merging the layers | Processes access the filesystem tree through this directory |

An illustrative directory layout:

```text
/var/lib/container-storage/demo/
├── lower/
│   ├── layer-base/
│   └── layer-app/
├── upper/
├── work/
└── merged/
```

This is a conceptual layout only. Storage drivers manage layers using internal directories, links, and metadata; operators should never manually modify contents inside an engine's internal storage directories.

An illustrative Linux OverlayFS mount command looks like:

```bash
mount -t overlay overlay \
  -o lowerdir=/srv/overlay/lower-a:/srv/overlay/lower-b,\
upperdir=/srv/overlay/upper,\
workdir=/srv/overlay/work \
  /srv/overlay/merged
```

In this example, lower layers are listed in priority order used by OverlayFS; when a path exists in multiple lower layers, the version in the higher-priority layer is visible. `upperdir` and `workdir` must reside on the same filesystem so OverlayFS can perform copy-up operations and metadata updates. `workdir` must be dedicated to this mount and satisfy kernel requirements.

Once mounted, users read `/srv/overlay/merged` as a single filesystem tree. A file can be served from `upperdir` or `lowerdir` without the user needing to know its physical origin.

### 3. How OverlayFS Selects Files When Multiple Layers Share a Path

OverlayFS resolves a path in layer priority order. If the file exists in `upperdir`, the `upperdir` version is used. Otherwise, OverlayFS searches the lower layers in order. A file or directory in an upper layer can obscure content at the same path in lower layers.

Example:

```text
lowerdir:
  /etc/app/settings.yml   -> port: 8080
  /etc/app/defaults.yml   -> mode: standard

upperdir:
  /etc/app/settings.yml   -> port: 9090

merged:
  /etc/app/settings.yml   -> port: 9090
  /etc/app/defaults.yml   -> mode: standard
```

An application reading `/etc/app/settings.yml` receives content from `upperdir`; `defaults.yml` is still read from `lowerdir`. Overriding a single file does not force copying the entire base filesystem tree.

For directories, OverlayFS can merge entries from multiple layers. If a directory in `upperdir` shares a name with a lower directory, child entries from both sides can appear together in the merged view, unless metadata marks the directory as opaque or another masking rule applies. Adding a file to `/etc/app` therefore does not automatically hide the remaining files from the base directory.

### 4. Copy-on-Write: What Happens When a Container Writes a File?

CoW defers copying until a write operation occurs. When a file exists only in `lowerdir` and a process needs to modify it, OverlayFS performs *copy-up*: creating a copy in `upperdir`, preserving necessary content and metadata per filesystem semantics, and then continuing write operations on the upper copy.

General workflow:

1. The application opens a file in the merged view for reading. If it exists only in `lowerdir`, the kernel reads directly from the lower layer.
2. The application opens the file for writing or performs an operation that modifies content.
3. OverlayFS checks whether the file already exists in `upperdir`.
4. If not, OverlayFS copies up the file from `lowerdir` to `upperdir` and handles required metadata.
5. Modifications are written to the `upperdir` copy; the lower layer remains unchanged.
6. Subsequent reads/writes see the `upperdir` version according to precedence rules.

```mermaid
flowchart TD
    A[Application writes file] --> B{File already in upperdir?}
    B -->|Yes| C[Write directly to upperdir]
    B -->|No| D[Copy-up from lowerdir]
    D --> E[Create file copy in upperdir]
    E --> C
    C --> F[Merged view displays new version]
    F --> G[Lower layer unchanged]
```

Copy-up may copy the entire file content before modifying it, so a small edit to a large file can cause significant I/O and write volume on the first write. Once the file resides in `upperdir`, subsequent updates operate on that copy without repeating copy-up from `lowerdir`.

Not every write triggers a full file copy in the exact same way. OverlayFS may perform metadata copy-up, directory copy-up, or optimizations depending on the kernel, mount options, and filesystem features. Treat CoW as the general principle; exact costs depend on the operation and actual configuration.

### 5. Deleting Files and Whiteouts

A lower layer is immutable, so OverlayFS cannot delete files directly from that layer. When a process deletes a file existing only in `lowerdir`, OverlayFS creates a special object in `upperdir` to hide that file from the merged view. This object is called a *whiteout*.

A whiteout is not an ordinary data file. In OverlayFS, it may be represented by a character device node with major/minor numbers `0/0` or an empty file with specific extended attributes, depending on format and storage setup. During merging, OverlayFS recognizes the whiteout and omits the corresponding path from the lower layer.

Conceptual example:

```text
lowerdir:
  /usr/share/app/banner.txt
  /usr/share/app/readme.txt

upperdir:
  /usr/share/app/.wh.banner.txt   # illustrative whiteout

merged:
  /usr/share/app/readme.txt
```

The name `.wh.banner.txt` only illustrates the whiteout convention common in image layer formats; OverlayFS internally represents whiteouts with different metadata. Never manually create or delete whiteout objects inside an engine's storage directories.

When an entire lower directory's contents must be hidden, OverlayFS can use an *opaque directory* attribute. An opaque directory in `upperdir` prevents entries at the same path from `lowerdir` from merging into that directory. This mechanism is essential when image layers represent replacing or deleting a directory tree.

### 6. Copy-on-Write During Image Builds

Dockerfiles typically construct images by adding filesystem layers. Each layer stores changes relative to the prior state. When a command in a later layer deletes files created in an earlier layer, the size of the old layer's files remains inside the image; the new layer merely records deletion markers. Therefore, deleting files in a separate `RUN` instruction after adding them in an earlier layer may not shrink the image as expected.

Unoptimized example:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache build-base
COPY . /src
RUN make -C /src
RUN rm -rf /src /var/cache/apk/*
```

If `/src` and build artifacts were created in earlier layers, the `rm` command in a later layer only hides/removes them in the final image's merged view; bytes in earlier layers can remain in the distributed blobs.

You can combine creation and cleanup of temporary data generated within the same `RUN` step, such as package download caches and intermediate files created in that command. Deleting a directory that was `COPY`'d in an earlier layer still creates only masking/deletion markers; the source data remains in the earlier layer.

```dockerfile
FROM alpine:3.20
COPY . /src
RUN apk add --no-cache --virtual .build-deps build-base \
    && make -C /src \
    && install -D /src/bin/service /usr/local/bin/service \
    && apk del .build-deps \
    && rm -rf /tmp/* /var/cache/apk/*
```

In real-world projects, multi-stage builds typically separate toolchains and intermediate artifacts from the runtime image:

```dockerfile
FROM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=10001:10001 /out/service /usr/local/bin/service
USER 10001
ENTRYPOINT ["/usr/local/bin/service"]
```

Here, the final image receives only the runtime binary from the build stage. Toolchains, sources, and intermediate files are excluded from the runtime filesystem unless explicitly copied. This reduces image size, attack surface, and data transferred.

### 7. What Is the Lifecycle of a Container's Writable Layer?

When creating a container from an image, the engine usually creates a dedicated writable layer for the container. Changes to the merged filesystem are written to this layer unless the path lies on an independent mount. When the container stops, the writable layer persists alongside container metadata so the container can be restarted. When the container is removed, the writable layer is typically deleted along with it.

| Operation | Image layers | Writable layer |
|---|---|---|
| Create container | Used as read-only base layers | Created specifically for the container |
| Write file in rootfs | Unchanged | Copied-up or created here |
| Delete base file | Unchanged | Stores whiteout/metadata hiding the base file |
| Stop container | Unchanged | Usually remains with the container |
| Restart same container | Reused | Previous changes typically remain |
| Remove container | Image remains if still referenced | Writable layer is usually discarded |
| Create new container from same image | Shares image layers | Fresh, independent writable layer created |

Because the writable layer is tied to the container's lifecycle, it is not a place for durable data. If a container is removed and recreated, data residing solely in the writable layer is lost. Data that must persist across deployments should be stored in volumes, bind mounts, or external storage services.

### 8. Volumes and Bind Mounts Sit Outside the Writable Layer

When a volume or bind mount is attached to a path inside a container, content at that path comes from the separate mount rather than the container's writable layer. Writes to the mount go directly to the underlying storage. This allows data to outlive container deletion and recreation, depending on the lifecycle of the volume or host directory.

Example:

```bash
# Create a Docker-managed volume
docker volume create app-data

# Mount the volume into the application's data directory
docker run -d --name app \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  my-app:1.0

# Inspect the volume
docker volume inspect app-data
```

Bind mounts work when sharing a specific host directory:

```bash
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  my-app:1.0
```

Volumes and bind mounts do not perform rootfs writable-layer copy-up at the mount path. They use their own storage mechanisms. Even so, you must manage ownership, write permissions, backups, consistency, and security of the source data. A writable mount can modify host or volume data immediately.

### 9. Impact of CoW on Performance and Disk Usage

CoW saves disk space when multiple containers share immutable layers. An image layer is stored once and can be referenced by many containers. Each container only needs a small writable layer for its own changes.

However, CoW also introduces costs:

- **First-write copy-up:** writing to a large file in a lower layer may require copying the file to the upper layer before updating.
- **Metadata and lookups:** many layers can increase path lookup overhead, metadata work, and whiteout handling.
- **Write storage usage:** modified data in `upperdir` consumes extra disk space; deleting lower files does not necessarily free image blobs.
- **I/O and latency:** workloads writing many small files, frequently updating large files, or needing low latency may not suit union filesystem writable layers.
- **Filesystem limits:** performance and features depend on the kernel, underlying filesystem, storage driver, mount options, and workload.

Databases or stateful file-processing workloads should generally use volumes or storage designed for data writes. The writable layer is better suited for temporary changes, small runtime files, or cases where data does not need to survive container removal.

### 10. Different CoW Implementations

OverlayFS is a common union filesystem implementation on Linux, but it is not the only storage mechanism. Container engines and runtimes can use various storage backends:

| Technology/backend | General organization | Characteristics to understand |
|---|---|---|
| OverlayFS | Merges lower directories with an upper directory | File/metadata copy-up, whiteouts, and merged mounts |
| Btrfs | Subvolumes and snapshots sharing extents via CoW | Fast snapshots, block sharing; requires managing space and fragmentation |
| ZFS | Datasets, snapshots, and block-level CoW | Checksums and snapshots; pool layout, record size, and memory impact operations |
| Device Mapper thin provisioning | Thin pools and snapshot block devices | Block-level CoW; requires monitoring thin pool data/metadata capacity |
| `fuse-overlayfs` | FUSE-based OverlayFS-compatible implementation | Useful in rootless setups or kernels lacking needed features; performance and compatibility differ from kernel OverlayFS |

Storage driver names, support levels, and recommendation status change across engine versions, kernels, and operating systems. Do not assume all containers use OverlayFS or that all CoW happens at the file level. Some backends perform CoW at the block or extent level; capacity measurement and write costs will differ.

### 11. Observing the Merged Filesystem in a Docker Environment

Useful commands to inspect the storage backend and container changes:

```bash
# View daemon storage driver and filesystem information
docker info

# View container storage configuration details
docker inspect app

# View paths changed relative to the base image
docker diff app

# View image, container, and volume disk usage
docker system df -v
```

`docker diff` typically displays added (`A`), changed (`C`), or deleted (`D`) entries in the container's filesystem compared to the base image. This command helps identify log files, caches, or temporary files accumulating in the writable layer. It is not a precise tool for measuring copied-up bytes and does not display contents of volumes or bind mounts as writable-layer changes.

On a Linux host, you can inspect OverlayFS-related mounts:

```bash
# Find overlay mounts
findmnt -t overlay

# View the current process's mount table
grep ' - overlay ' /proc/self/mountinfo
```

Internal storage driver paths vary by version and configuration. Avoid directly modifying `upperdir`, `lowerdir`, `workdir`, or daemon-managed data while the daemon is running. Use official APIs and management commands to work with images, containers, and volumes.

### 12. Hands-On Practice: Observing Writable Layers and Volumes

The following experiment demonstrates the difference between data written to the writable layer and data written to a volume:

```bash
# Create a test volume
docker volume create cow-lab-data

# Run a container with one file written to the writable layer and one to the volume
docker run -d --name cow-lab \
  --mount type=volume,src=cow-lab-data,dst=/data \
  alpine sh -c 'echo layer-file > /layer-file; echo volume-file > /data/volume-file; sleep 300'

# Inspect changes in the writable layer
docker diff cow-lab

# Remove the container
docker rm -f cow-lab

# Create a new container attaching the same volume
docker run --rm \
  --mount type=volume,src=cow-lab-data,dst=/data \
  alpine sh -c 'test ! -e /layer-file && cat /data/volume-file'

# Clean up the volume after completing the experiment
docker volume rm cow-lab-data
```

After removing the first container, `/layer-file` in the writable layer is gone because that layer disappeared with the removed container. `/data/volume-file` remains in the volume and is read by the new container. The final volume removal command is only for test volumes containing no data to keep.

### 13. Principles for Image and Storage Design

- Keep image layers immutable and reusable; choose suitable base images and avoid baking frequently changing runtime data into images.
- Combine temporary file creation and cleanup in the same layer where appropriate; use multi-stage builds to exclude toolchains and intermediate artifacts from the final image.
- Never write long-lived data into a container's writable layer.
- Use volumes or bind mounts for data that must persist; configure appropriate read/write permissions and backup policies.
- Monitor writable layer, image cache, volume, and storage backend usage; clean up resources via management tools rather than modifying internal directories.
- Test write-heavy workloads to measure copy-up, I/O, and latency costs on your actual storage driver.
- Distinguish OverlayFS file-level copy-up from block/extent-level CoW in other backends.

Filesystem merging allows multiple image layers to be presented as one directory tree. Copy-on-write keeps base layers immutable and isolates writes in a dedicated writable layer, reducing data duplication and enabling rapid container startup. Understanding how upper/lower layers, whiteouts, copy-up, and volumes work together helps operators design leaner images, predict I/O costs, and choose the right storage location for an application's lifecycle.
