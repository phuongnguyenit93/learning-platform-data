# Read-Only Image Layers and Per-Container Writable Layers

In the **Container Image Structure, Layers, and Filesystems** chapter, this lesson explains how an image's filesystem is combined with a separate writable layer when a container is created. An image typically consists of multiple shareable read-only layers; each container created from that image gets its own writable layer to store changes during its lifecycle. This mechanism enables fast container creation, saves disk space, and keeps the underlying image immutable, while directly affecting write performance and how long-lived data should be stored.

This is foundational knowledge in the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module: learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Grasping the boundary between image layers, writable layers, and volumes helps prevent data loss when replacing containers.

## Learning Objectives

After this lesson, learners can:

- Distinguish read-only image layers from a container's writable layer.
- Explain how copy-on-write isolates changes per container.
- Describe the role of OverlayFS and the concepts of `lowerdir`, `upperdir`, `workdir`, and merged view.
- Recognize copy-up and whiteout behaviors and their impact on disk usage.
- Observe filesystem changes using Docker commands.
- Choose between a writable layer, named volume, bind mount, or `tmpfs` based on data lifecycle.
- Explain why a writable layer is suitable for temporary changes rather than long-term application data.

## 1. Images Are Built from Read-Only Layers

A container image is a filesystem template paired with the metadata needed to launch an application. Images are typically represented as a stack of layers. Each layer holds a set of filesystem changes relative to the previous state, such as adding files, directories, or metadata.

For example, an application image might consist of:

```text
Image: orders-api:1.0
┌────────────────────────────────────┐
│ Layer 4: application & config      │  read-only
├────────────────────────────────────┤
│ Layer 3: application libraries     │  read-only
├────────────────────────────────────┤
│ Layer 2: runtime & packages        │  read-only
├────────────────────────────────────┤
│ Layer 1: base filesystem           │  read-only
└────────────────────────────────────┘
```

When building an image, build steps produce filesystem states and metadata. Layers published in an image are treated by the runtime as immutable content. When pulling an image, the engine or snapshotter stores layers by digest and can reuse existing layers if their contents match.

Multiple images can share base layers. For instance, two images built from the same base image can reference the same base layers. As a result, registries and host machines do not need to store multiple copies of identical layer contents when the storage mechanism supports sharing.

Image layers are not independent physical disks. They are stored filesystem deltas stacked and applied in order. The container runtime uses a storage driver or snapshotter to present a unified root filesystem to the process.

## 2. When Creating a Container, the Runtime Adds a Writable Layer

When creating a container from an image, the engine keeps the read-only image layers intact and adds a dedicated writable layer for that container. The application sees a single merged directory tree in which data from the image appears as a normal filesystem.

```text
Container A                         Container B
┌─────────────────────────┐         ┌─────────────────────────┐
│ Writable layer A        │         │ Writable layer B        │
│ A's isolated changes    │         │ B's isolated changes    │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 4 (RO)      │◄───────►│ Image layer 4 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 3 (RO)      │◄───────►│ Image layer 3 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 2 (RO)      │◄───────►│ Image layer 2 (RO)      │
├─────────────────────────┤         ├─────────────────────────┤
│ Image layer 1 (RO)      │◄───────►│ Image layer 1 (RO)      │
└─────────────────────────┘         └─────────────────────────┘
```

Containers A and B can share the read-only layers of the same image. Writable layer A and writable layer B are independent. If container A modifies a file originally located in the image, that change is saved in A's writable layer; container B continues seeing the original content from the image until B itself modifies that file.

Crucially, the writable layer belongs to each individual container, not to the image, and is not a shared writable layer across containers. Creating a new container from the same image creates a new, initially nearly empty writable layer.

## 3. How Does Copy-on-Write Work?

Many storage drivers use a copy-on-write (CoW) mechanism. When a process only reads a file residing in a read-only layer, the runtime can read directly from that layer. When the process needs to modify the file, the storage driver creates a writable copy in the writable layer and applies changes to the copy. The original image content remains unmodified.

In OverlayFS, this operation is commonly called **copy-up**:

1. The application opens a file in a lower layer for reading. Content is read from the lower layer.
2. The application requests to write or modify the file.
3. OverlayFS copies the file from the lower layer up to the upper layer if it is not already present in upper.
4. Changes are written to the copy in the upper layer.
5. Subsequent accesses see the upper layer version through the merged view.

For example, an image contains `/etc/app.conf` with default settings. Container A edits this file. The runtime creates a copy-up in A's writable layer and writes the new configuration. Container B is unaffected because B's writable layer is independent.

```text
Before modification
Merged view: /etc/app.conf ─────► lower layer (RO)

After container A edits the file
A's merged view: /etc/app.conf ─► upper layer A (RW)
B's merged view: /etc/app.conf ─► lower layer (RO)
```

Copy-on-write avoids copying the entire image when creating a container. However, the first write to a large file may need to copy the file up to the writable layer, incurring extra I/O and disk usage. Actual performance depends on the storage driver, file size, workload pattern, and underlying storage hardware.

## 4. OverlayFS: Lower, Upper, Work, and Merged

OverlayFS is a union filesystem commonly used to merge directories into a single filesystem view. In container architectures, common terms include:

- **lowerdir:** one or more directories containing the read-only image layers.
- **upperdir:** directory holding the container's writable changes.
- **workdir:** internal working directory used by OverlayFS during filesystem operations; must reside on the same filesystem as `upperdir` per OverlayFS requirements.
- **merged:** mount point providing the unified filesystem view to the container.

```mermaid
flowchart TD
    A[Lower layers: RO image] --> M[Merged filesystem view]
    B[Upper layer: container RW] --> M
    W[Work directory: OverlayFS metadata] -. supports operations .-> B
    M --> P[Container process reads and writes]
```

When a path exists in `upperdir`, that version typically takes precedence in the merged view. If absent from `upperdir`, OverlayFS searches the `lowerdir` layers in order. The runtime can stack multiple lower layers sequentially to reconstruct the image filesystem.

Docker's implementation details depend on the storage driver and version. On Linux, `overlay2` is an OverlayFS storage driver widely used in both older and current Docker installations depending on configuration. Other versions or platforms may use snapshotters or different storage backends. Never assume all engines share identical physical directory layouts.

## 5. Deleting Files in Read-Only Layers: Whiteouts

Suppose an image contains `/etc/legacy.conf`, and the application inside the container wants to delete it. Read-only layers cannot be modified directly. The storage driver must represent the deletion in the upper layer.

OverlayFS uses a **whiteout** to hide files in lower layers. A whiteout is a special marker indicating that the corresponding path should not appear in the merged view. It does not erase bytes of the original file from the image layer.

```text
Lower layer (RO)                 Upper layer (RW)
/etc/legacy.conf                 whiteout: /etc/legacy.conf

Merged view
/etc/legacy.conf                 does not appear
```

If a directory or directory tree is deleted, the storage driver can use whiteout markers or an opaque directory to hide the corresponding lower contents. Exact representations depend on the filesystem and layer format.

This explains why deleting files inside a container does not shrink the image. The data remains in the read-only layers; the writable layer only stores the masking marker or required changes. To remove data permanently from an image, update the build process and produce a new image without that file in its published layers.

## 6. Separate Writable Layers Isolate Changes Across Containers

Suppose the same `nginx:alpine` image is used to create two containers. Container A writes `/tmp/marker`, while container B makes no changes. Because each container has its own writable layer, the file created by A does not automatically appear in B.

Example:

```bash
# Create container A and write a file to A's writable layer
docker run -d --name layer-a nginx:alpine \
  sh -c 'echo from-a > /tmp/marker; nginx -g "daemon off;"'

# Create container B from the same image
docker run -d --name layer-b nginx:alpine \
  sh -c 'nginx -g "daemon off;"'

# The file exists only in A's writable layer
docker exec layer-a cat /tmp/marker
docker exec layer-b cat /tmp/marker
```

In this example, reading the file in B reports that the file does not exist. The base image is shared, while filesystem changes are stored separately per container.

You can observe the filesystem changes tracked by Docker in the writable layer:

```bash
docker diff layer-a
docker diff layer-b
```

`docker diff` typically displays added (`A`), changed (`C`), or deleted (`D`) states relative to the container's filesystem. Contents inside volumes or bind mounts are not tracked as writable-layer changes in the same way.

When terminating a container:

- `docker stop` only stops the process; the writable layer is preserved with the stopped container.
- `docker start` restarts that same container and keeps changes in its writable layer.
- `docker rm` deletes the container and its writable layer; data residing only in this layer is lost.
- Creating a new container from the same image creates a fresh writable layer and does not inherit changes from the old container.

This is why long-lived business data must not be stored solely inside the writable layer.

## 7. How Do Writable Layers Differ from Volumes and Bind Mounts?

Writable layers fit temporary changes tied to a container's lifecycle. For data that must survive container deletion and recreation, use volumes or bind mounts.

| Storage method | Data location | Typical lifecycle | Best suited for |
|---|---|---|---|
| Image layer | Inside the image, read-only at runtime | Exists with the image | Binaries, libraries, default files |
| Writable layer | Container-specific writable layer | Exists while container is kept; lost when container is removed | Temp files, small caches, runtime changes not needing retention |
| Named volume | Engine-managed storage | Independent of container lifecycle | Databases, uploads, persistent application data |
| Bind mount | Path on the host | Follows host data lifecycle | Source code during development, intentionally shared host directories |
| `tmpfs` mount | Host/kernel memory | Usually lost when container stops or is removed | Sensitive temp files or ephemeral data avoiding disk writes |

Example using a named volume for PostgreSQL data:

```bash
docker volume create pg-data

docker run -d --name db \
  -e POSTGRES_PASSWORD=change-me \
  -v pg-data:/var/lib/postgresql/data \
  postgres:16
```

Database data is written to the `pg-data` volume, separate from the container's writable layer. If container `db` is removed and recreated with the same volume, the data in the volume can be reattached, provided the volume was not deleted and its storage remains intact.

Example bind-mounting a development directory:

```bash
docker run --rm -it \
  --mount type=bind,source="$PWD",target=/workspace \
  -w /workspace \
  node:22-alpine sh
```

A bind mount shares a host path with the container. Permissions and contents depend on the host filesystem. When the daemon runs remotely, the source path is typically resolved on the daemon host; verify your endpoint and path before running.

## 8. Writable Layers Carry Performance and Space Costs

Copy-on-write saves work at container creation because the whole image does not need copying, but the writable layer introduces characteristics you should understand:

- **Copy-up:** the first write to a lower-layer file may need to copy the file up to the upper layer. For large files, I/O overhead can be significant.
- **Many small files:** creating or modifying large numbers of files can increase metadata overhead and filesystem operations.
- **Gradual growth:** logs, caches, temporary files, and application data can cause the writable layer to grow over time.
- **Data management difficulty:** the writable layer is tied to a specific container, so replacing the container risks losing data unless moved to a volume.
- **Backup capability:** data in the writable layer lacks an independent lifecycle and backup workflow like dedicated managed volumes.

For databases, message brokers, or write-heavy workloads, place data directories on volumes or dedicated storage. Do not treat the writable layer as a substitute for persistent storage design.

## 9. Observing Writable Layer Size and State

Docker provides commands to inspect container changes and disk usage:

```bash
# Show containers with size information
docker ps -s

# View detailed writable layer and root filesystem sizes
docker inspect --size \
  --format '{{.Name}} writable={{.SizeRw}} rootfs={{.SizeRootFs}}' \
  layer-a

# View filesystem changes
docker diff layer-a

# Overview of image, container, volume, and build cache disk usage
docker system df -v
```

`SizeRw` represents the size of changes in the writable layer as reported by Docker; `SizeRootFs` is the container's root filesystem size as calculated by the engine. Results can vary across storage drivers, snapshotters, and versions. Shared capacity across image layers also means total disk consumption is not simply the sum of all displayed numbers.

Never manually delete storage driver directories to reclaim space. Use Docker management commands, identify which containers, images, or volumes consume space, and remove resources according to a confirmed lifecycle policy.

## 10. Creating a New Image from Changes: Why Edit the Dockerfile Instead?

A container can be committed into a new image using `docker commit`, creating an image layer containing changes from the writable layer. However, this is rarely a good practice for managing application images in long-term development workflows.

Example:

```bash
docker commit layer-a debug-image:manual
```

This command creates an image from the container's state using Docker's commit mechanism. Data in volumes is not packaged this way. Committing also does not replace a reproducible, reviewable, and testable build workflow.

In standard workflows, update the Dockerfile/Containerfile and rebuild the image:

```dockerfile
FROM nginx:alpine
COPY ./site/ /usr/share/nginx/html/
COPY ./nginx.conf /etc/nginx/conf.d/default.conf
```

Then build and tag explicitly:

```bash
docker build -t registry.example.com/web/site:1.2.0 .
```

Dockerfiles describe changes in a reviewable, automated, and reproducible way. Image layers produced during a build are read-only when containers run. Unintended runtime changes in a writable layer never silently become part of the base image.

## 11. Considerations Across Different Storage Drivers

The model of read-only image layers plus a per-container writable layer is a universal concept, though storage implementation varies by engine and backend:

- Docker on Linux may use OverlayFS/`overlay2` or another configured storage backend.
- Podman may use OverlayFS via `containers/storage` and other storage configurations.
- containerd uses snapshotters; OverlayFS is a common choice, though other snapshotters exist.
- Some platforms have custom filesystems or storage drivers that do not map directly to `lowerdir`/`upperdir` directories like OverlayFS.

Therefore, learn the concepts of layers, snapshots, writable diffs, and copy-on-write before studying internal directory paths of a specific driver. Internal storage paths can change across versions and configurations; applications should never depend on them.

## 12. Common Misconceptions

### Editing a file inside a container modifies the original image

Image layers are read-only. Changes during container execution are stored in a dedicated writable layer. The original image is untouched.

### Containers from the same image share a writable layer

They can share read-only layers, but each container has its own writable layer. Changes in one container do not appear automatically in another.

### Removing a container only deletes the process; all data stays

Removing a container typically removes its writable layer. Data existing only in this layer is lost; named volumes and bind mounts have independent lifecycles.

### A volume is another layer of the image

A volume is a storage mechanism mounted into the container with an independent lifecycle. It is neither a read-only image layer nor the default writable layer.

### Deleting a file inside a container removes it from the image

Storage drivers use whiteouts or equivalent markers to hide the file in the merged view. The file's contents can still reside in the image's read-only layers.

### Writable layers are always as fast as volumes

Copy-on-write and copy-up can increase write overhead. For write-heavy workloads or data needing long-term persistence, volumes or dedicated storage are generally better suited.

## Self-Check

1. Why can two containers created from the same image see different contents in `/etc/app.conf`?
2. What problem do copy-on-write and copy-up solve when a container modifies a file in an image layer?
3. How does OverlayFS use `lowerdir`, `upperdir`, `workdir`, and the merged view?
4. How do whiteouts represent file deletion in lower layers?
5. What happens to the writable layer when a container is stopped, started, and removed?
6. When should you use a named volume or bind mount instead of the writable layer?
7. Why does `docker commit` not replace a Dockerfile and reproducible image build pipeline?

By distinguishing read-only layers, isolated writable layers, and volumes, learners can predict where data is written, understand copy-on-write costs, and choose the right storage option for a containerized application's lifecycle.
