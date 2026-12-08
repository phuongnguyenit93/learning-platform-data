# Images, Read-Only Layers, and Container Writable Layers

## 1. How Do Images and Containers Differ?

A container image is an immutable package describing the filesystem and configuration needed to launch an application. An image is typically built from multiple filesystem layers stacked on top of one another. When creating a container from an image, the runtime provides a unified filesystem view and a separate writable area for that container.

Three concepts should be distinguished:

- **Image:** a filesystem template and metadata used to create containers. Images are shared across multiple runs and containers.
- **Image layer:** a layer of filesystem changes, usually stored as immutable, read-only content.
- **Container writable layer:** a private writable layer attached to a container created from an image. Changes in the unified filesystem are stored here via copy-on-write or the storage driver's snapshot mechanism.

For example, two containers can be created from the same Ubuntu image. They share the read-only image layers, while each container has its own writable layer. If container A modifies an application configuration file, that change does not alter the image or container B's filesystem.

In **Computer Science System Foundations**, this model connects filesystems, layered storage, copy-on-write, container runtimes, and data lifecycle management. It explains how containers start quickly, share image disk space, and still give each instance an isolated filesystem space.

## 2. Layered Filesystem Model

An image typically consists of multiple read-only layers. The runtime stacks them in order to form the container's filesystem. On top sits the container's private writable layer.

~~~mermaid
flowchart TD
    U["Unified filesystem seen by the application"]
    W["Writable layer of container A"]
    L3["Image layer 3: application and configuration"]
    L2["Image layer 2: libraries"]
    L1["Image layer 1: base filesystem"]
    U --> W --> L3 --> L2 --> L1
~~~

The diagram illustrates layer ordering; actual implementation depends on the storage driver or snapshotter. Image layers are shared base data. The writable layer belongs to a specific container.

When the application reads a path, the unified filesystem looks up the matching object from top layer to bottom layer according to the driver's rules. If the file has been created or modified in the writable layer, the upper-layer version is seen. If no change exists, the runtime can read content directly from an image layer.

When the application creates a new file, the file is placed in the writable layer. When the application modifies a file residing in a read-only image layer, the copy-on-write mechanism typically creates a copy in the writable layer and applies changes to that copy. The original image layers remain unchanged.

## 3. How Are Image Layers Stored and Shared?

Modern image formats such as the OCI Image Format represent an image using metadata and content blobs. A manifest references an image config and a list of layers. Each layer describes a filesystem changeset, commonly packaged as an archive.

A layer can contain:

- Newly added files.
- Changed file content or metadata.
- Directory and permission information.
- Deletion markers for lower-layer objects (whiteouts) according to the layer format convention.

Layers are typically identified by content digest. Thanks to content-addressable identification, the runtime can tell whether a blob already exists locally and avoid re-downloading identical data. Multiple images can share base layers.

For example, two different images may share the same base layer containing the OS user space and core libraries, after which each image adds its own application. When pulling the second image, the runtime only needs to download the missing blobs.

In OCI, the manifest contains descriptors referencing blobs by digest; the image config also stores root filesystem information, including layer DiffIDs based on uncompressed content. This organization enables content identification and integrity verification. Users typically interact through **pull**, **inspect**, or image management commands rather than manually editing blobs.

## 4. Image Layers Are Immutable and Read-Only

Once an image is built, its layers are treated as immutable. When a container runs, the application does not write back into image layers. Changes are saved in the container's private writable area or an external mount.

Immutability provides several benefits:

- Multiple containers can share the same layers without overwriting each other's data.
- Images can be cached and distributed by digest.
- Deploying the same image produces a more consistent base filesystem environment.
- The runtime can avoid copying the entire filesystem when creating each container.
- Images can be inspected, signed, vulnerability-scanned, and versioned as artifacts.

However, immutability does not guarantee that an image is always secure or identical across builds. An image can contain outdated libraries, improper configurations, or accidentally packaged secrets. Provenance, versions, digests, and build pipelines still need to be managed.

## 5. The Container Writable Layer

When creating a container from an image, the runtime creates a private writable area for the container. This area is also called the container layer, or `upper` layer in some OverlayFS implementations.

The writable layer stores changes arising during the container's lifecycle, such as:

- Log files written by the application to the filesystem.
- Configuration files modified while the container runs.
- Temporary and cache files created by the application.
- New files created in image directories.
- Copy-up copies of files located in read-only layers that are modified.

If two containers use the same image, each container has its own writable layer:

~~~mermaid
flowchart TD
    I["Shared read-only image layers"]
    A["Writable layer A"]
    B["Writable layer B"]
    CA["Container A"]
    CB["Container B"]
    I --> A --> CA
    I --> B --> CB
~~~

Changes made by A stay in writable layer A. Container B continues seeing its own filesystem, backed by the shared image layers and writable layer B.

The writable layer usually persists when a container stops and restarts as the same container object. When the container is removed, the runtime typically deletes this writable area. Therefore, the writable layer should not be treated as storage for data that must survive container deletion.

## 6. Copy-on-Write and Copy-Up

**Copy-on-write (CoW)** is a technique that defers copying data until a write operation occurs. When only reading, the system can use data from the base layer directly. When an object in a read-only layer needs modification, the storage driver creates a writable version in the upper layer.

For a file residing in an image layer, the general flow can be:

1. The application opens the file for reading: content is served from the image layer.
2. The application opens the file for writing or modification.
3. The driver creates a copy of the file in the writable layer (copy-up).
4. The write operation is performed on the copy in the writable layer.
5. From then on, the unified filesystem returns the writable-layer version.

~~~mermaid
flowchart TD
    R["Read configuration file"]
    LOWER["File in read-only image layer"]
    W["Request to modify file"]
    COPY["Copy-up to writable layer"]
    UPPER["Update copy in writable layer"]
    VIEW["Unified filesystem shows new version"]
    R --> LOWER --> W --> COPY --> UPPER --> VIEW
~~~

Copy-up typically occurs when a lower-layer object needs modification. If the file is already in the writable layer, subsequent writes do not need another copy-up from the image. Copy-up details can depend on the filesystem, kernel, storage driver, and operation type; do not assume every case copies the exact same number of bytes.

### 6.1. Performance Impact

Copy-up can make the first write to a large file take more time and I/O than expected. For example, an application might change only a few bytes in a very large configuration file, yet the driver may need to copy the file to the upper layer before modifying it.

Consequently:

- Read-heavy access to image layers benefits from shared base data.
- The first write to a lower-layer file can incur copy-up cost.
- Creating a new file in the writable layer does not need to copy a base file.
- Repeated writes to a file already copied up typically operate on the upper-layer version.
- Write-heavy workloads or large-file writes should be evaluated with real benchmarks of the storage driver.

Copy-on-write avoids copying the entire filesystem at container creation, but it does not make every write operation free.

## 7. OverlayFS: How Linux Merges Layers

On Linux, OverlayFS is a union-mount filesystem that combines one or more read-only base directory trees with a writable directory tree.

Common components:

- **lowerdir:** one or more base directory trees, typically read-only.
- **upperdir:** writable directory tree storing new and modified files.
- **workdir:** working directory needed by OverlayFS for certain internal operations.
- **merged:** mount point where processes see the unified filesystem.

~~~mermaid
flowchart TD
    LOWER["lowerdir: image layers"]
    UPPER["upperdir: container changes"]
    WORK["workdir: internal metadata"]
    OFS["OverlayFS"]
    MERGED["merged: filesystem seen by container"]
    LOWER --> OFS
    UPPER --> OFS
    WORK --> OFS
    OFS --> MERGED
~~~

A runtime may use OverlayFS or another storage driver/snapshotter. Docker historically used the **overlay2** storage driver on Linux; newer versions may use snapshotters or other storage backends depending on configuration. The OCI image format does not require runtimes to use OverlayFS.

### 7.1. Object Lookup

When reading a path in the merged view, OverlayFS evaluates layers in priority order. If an object exists in `upperdir`, that version typically shadows the object at the same path in `lowerdir`. If `upperdir` lacks the object, the system searches the lower layers.

Directories with the same name across layers are merged according to OverlayFS rules, unless metadata such as an opaque directory hides the lower contents.

### 7.2. Deleting Files and Whiteouts

If a file exists only in `lowerdir` and the application requests deletion, the filesystem cannot directly delete data from the read-only image layer. Instead, OverlayFS uses a marker object called a **whiteout** in `upperdir` to hide the lower-layer file from the merged view.

If deleting a file that already resides in `upperdir`, the driver can delete that version directly. For directories, opaque directory and whiteout rules express hiding part or all of the contents from lower layers.

Whiteouts are metadata controlling how layers are applied, not ordinary application content. When an image is packaged into a new layer, deletion markers must be represented so that when layers are applied, deleted files do not reappear.

## 8. Image Layers During Builds

A Dockerfile or similar build tool typically creates an image through a sequence of steps. Some steps create filesystem changes; other steps mainly alter image configuration metadata.

Example:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache ca-certificates
WORKDIR /app
COPY app ./app
ENV APP_MODE=production
USER 10001
ENTRYPOINT ["/app/app"]
~~~

At a high level:

- **FROM** selects the base image.
- **RUN** executes commands in the build environment and typically creates a filesystem changeset.
- **COPY** adds content to the image filesystem.
- **WORKDIR**, **ENV**, **USER**, and **ENTRYPOINT** primarily set container metadata/configuration and do not necessarily create a new filesystem layer.
- **ENTRYPOINT** and **CMD** determine the default program when the container starts.

The actual number of layers and build caching behavior depend on the builder, image format, and instructions used. Do not assume every line in a Dockerfile always creates a separate filesystem layer.

### 8.1. Why Instruction Order Affects Caching

The builder can reuse results from earlier steps if inputs and instructions for those steps have not changed. If an early step changes, subsequent steps may have to re-run.

For instance, rarely changing dependencies are copied before source code to leverage caching:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
~~~

If you copy all source code before installing dependencies, modifying a single application file can invalidate the install step's cache. Optimizing build cache reduces build and image transfer times, though dependency lockfiles and inputs must still be properly managed.

### 8.2. Do Not Delete Secrets in a Later Layer

Suppose one layer adds a file containing a password, and a subsequent layer deletes that file. The deleted file may not appear in the final merged filesystem, yet the sensitive bytes remain in the earlier layer of the image.

Because an image consists of immutable layers, a new layer can only shadow or mark old content as deleted; it does not rewrite the earlier layer's blob. Therefore:

- Do not place tokens, private keys, or passwords into build layers.
- Use secret mounts or the builder/runtime's dedicated secret mechanism.
- Use **.dockerignore** to exclude unnecessary files from the build context.
- If a secret has been baked into an image, revoke the secret and rebuild a clean image; deleting the file in a later Dockerfile step is not enough.

## 9. How Do Writable Layers Differ from Volumes?

The writable layer is convenient for temporary container changes. Data that needs to exist independently of container lifecycles should be placed in volumes or bind mounts.

| Characteristic | Writable layer | Volume | Bind mount |
|---|---|---|---|
| Location | Writable area managed by the runtime for the container | Storage area managed by the runtime or plugin | Specified path on the host |
| Lifecycle | Tied to the container; usually deleted when the container is removed | Can persist after the container is removed | Data resides on the host, independent of the container |
| Sharing | Private to that container | Can be attached to multiple containers | Same path can be mounted into multiple containers |
| Performance | May incur copy-up and storage driver overhead | Depends on volume type and driver | Depends on host filesystem and path |
| Use cases | Temporary files, runtime changes not needing persistence | Databases, uploads, application data to retain | Source code, configs, or host directories needing direct access |

Example using a named volume:

~~~sh
docker volume create app-data
docker run -d --name app \
  -v app-data:/var/lib/app \
  my-app:1.0
~~~

Data written to **/var/lib/app** is stored in the volume. When the container is removed, the volume can persist until explicitly deleted.

Example bind mount:

~~~sh
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  my-app:1.0
~~~

The path **/srv/app-config** on the host is mounted into **/etc/app** in the container as read-only. Bind mounts can expose host data or allow the container to modify host data if write permissions are configured; restrict paths and permissions.

## 10. What Happens When a Container Stops, Restarts, or Is Removed?

The writable layer lifecycle differs from the image lifecycle:

- **Creating a container:** the runtime creates container metadata and a writable layer/snapshot based on the image.
- **Running a container:** processes read the unified filesystem; changes are written to the writable layer or external mounts.
- **Stopping a container:** processes exit; the writable layer is typically retained with the container object.
- **Restarting the same container:** changes in the writable layer typically remain.
- **Removing a container:** the writable layer tied to the container is usually reclaimed; data in volumes or bind mounts is not automatically deleted with the container.

~~~mermaid
stateDiagram-v2
    [*] --> Created: created from image
    Created --> Running: start
    Running --> Stopped: stop
    Stopped --> Running: restart
    Stopped --> Removed: remove container
    Created --> Removed: remove container
    Removed --> [*]
~~~

A new container created from the same image gets a fresh writable layer. It does not inherit runtime changes from an old container's writable layer.

Some tools allow creating a new image from a container's state, such as **docker commit**. This snapshots changes into a new image, but it does not replace a reproducible build process. Important data should still live in volumes or separately managed storage systems.

## 11. Inspecting Layers and Container Changes

Useful Docker commands:

List images:

~~~sh
docker image ls
~~~

View the step/layer history of an image:

~~~sh
docker history my-app:1.0
~~~

Inspect image metadata:

~~~sh
docker image inspect my-app:1.0
~~~

Create a test container:

~~~sh
docker run -d --name layer-demo alpine:3.21 sleep 600
~~~

Write a file to the container's filesystem:

~~~sh
docker exec layer-demo sh -c 'echo hello > /tmp/demo.txt'
~~~

View filesystem changes relative to the image:

~~~sh
docker diff layer-demo
~~~

**docker diff** typically lists paths added (`A`), changed (`C`), or deleted (`D`) in the writable layer. The output is a filesystem-level change view; it is not a measurement of NAND bytes or total device write amplification.

Clean up the test container:

~~~sh
docker rm -f layer-demo
~~~

When removing the container, the example's writable layer is reclaimed. The **alpine:3.21** image remains unless removed separately.

Commands and output may vary across Docker versions, runtimes, and storage drivers. For `containerd` or other runtimes, use the corresponding tools to inspect images, snapshots, and filesystem changes.

## 12. Read-Only Root Filesystem Mode

A container can be run with its root filesystem in read-only mode. This reduces where the application can write unexpected data.

Example:

~~~sh
docker run --read-only \
  --tmpfs /tmp \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  my-app:1.0
~~~

In this example:

- The container's root filesystem is requested in read-only mode.
- **/tmp** is a RAM-backed `tmpfs` mount, suitable for temporary files.
- **/var/lib/app** is a writable volume for storing data that needs to persist.

Applications must be designed to write to the granted paths. Some programs need to write PID files, caches, sockets, or logs in other directories; configure those paths explicitly before enabling a read-only root filesystem.

Read-only mode on the root filesystem does not automatically make volumes or bind mounts read-only. Each mount has its own permissions and must be configured accordingly.

## 13. Impact of the Writable Layer on Performance and Disk Space

The writable layer is convenient, but it carries costs:

- Copy-up increases I/O and latency on the first modification of a lower-layer file.
- Many small files and metadata operations can create storage driver overhead.
- Writing large data into the writable layer increases the container snapshot size.
- Deleting lower-layer files can create whiteouts rather than immediately reclaiming bytes in image layers.
- Write-heavy containers can fill up the host filesystem even if the initial image was small.

In particular, database applications perform heavy writes, random updates, and require durability control. Placing a database data directory in the writable layer can incur copy-up or storage driver overhead and tie data to the container lifecycle. Use volumes or dedicated storage, then validate performance and durability according to application requirements.

Also distinguish downloaded image size from active container disk usage. An image can be shared by many containers, while each container has its own writable portion. Space reported by management tools may account for shared layers differently than summing individual image sizes, so do not simply add displayed numbers without understanding how reporting works.

## 14. Managing Image Layers Effectively

Practices that keep images lean, builds fast, and maintenance straightforward:

- **Choose an appropriate base image:** include only the environment and libraries truly needed.
- **Order build steps thoughtfully:** place rarely changing dependencies before frequently changing source files to leverage cache.
- **Combine related operations when appropriate:** avoid leaving temporary files or package caches in the final layer.
- **Use multi-stage builds:** build in a stage with full tooling, then copy only required artifacts to a smaller runtime stage.
- **Use .dockerignore:** prevent build outputs, logs, secret files, and local data from entering the build context.
- **Pin versions or digests:** identify the exact base image content used.
- **Scan images:** check for vulnerable libraries and insecure configurations.
- **Avoid writing persistent data to the writable layer:** move it to volumes or suitable storage.

Multi-stage build example:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
USER 10001
ENTRYPOINT ["/usr/local/bin/server"]
~~~

The runtime image contains only the binary and components needed to run, not the entire compiler and source tree from the build stage. The builder can reuse cached layers when inputs have not changed.

## 15. Image Security and Integrity

Image layers are artifacts distributed through registries. Therefore, image integrity and provenance directly affect the runtime environment.

Principles:

- Pull images only from trusted registries and sources.
- Verify digests or signatures if required by deployment processes.
- Use updated, vulnerability-scanned images.
- Never package secrets into layers, even if deleted in a later layer.
- Restrict container write permissions and prefer a read-only root filesystem when supported by the application.
- Mount only necessary volumes or bind mounts; avoid granting broad host access.
- Monitor writable layer usage to detect unexpected application writes.

A container does not automatically become secure just because image layers are read-only. An application permitted to write to the writable layer can still fill up the filesystem, write sensitive data, or alter runtime config files. Combine user permissions, capabilities, seccomp, LSM, mount policies, and resource limits.

## 16. Common Misconceptions

- **"Modifying a file in a container modifies the image."** Normal changes go into the container's writable layer; the original image layers remain immutable.
- **"All containers from the same image share a writable area."** They share the read-only base layers, but each has its own writable layer.
- **"Removing a container deletes data in its volumes too."** The writable layer is usually deleted; volumes and bind mounts have independent lifecycles.
- **"Every Dockerfile line creates exactly one layer."** Some instructions create filesystem changesets; many others only set configuration metadata.
- **"Deleting a secret in the final layer is enough."** The content can remain in an earlier layer; revoke the secret and rebuild a clean image.
- **"Copy-on-write copies only the few changed bytes."** Copy-up may need to copy the entire file or metadata depending on the implementation.
- **"Image layers always use OverlayFS."** OverlayFS is a common implementation on Linux; runtimes may use other storage drivers or snapshotters.
- **"A read-only root filesystem makes every path read-only."** Volumes, tmpfs, and bind mounts have independent permissions.

## 17. Key Takeaways

- An image consists of metadata and immutable filesystem layers; multiple images or containers can share base layers.
- A container created from an image gets a unified filesystem and a private writable area.
- The writable layer stores new files, modifications, and whiteouts; it is usually reclaimed when the container is removed.
- Copy-on-write defers copy-up until an object in a read-only layer needs modification.
- OverlayFS typically uses `lowerdir`, `upperdir`, `workdir`, and a `merged` view to combine layers.
- Deleting files belonging to a lower layer requires whiteout metadata so the file does not appear in the unified filesystem.
- Volumes and bind mounts suit data that needs to persist independently of the container lifecycle.
- A read-only root filesystem can curb unexpected writes; separate mounts retain independent permissions.
- Manage layers, build caches, secrets, digests, and image sources to control performance, disk usage, and security.
