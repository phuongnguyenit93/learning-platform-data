# Distinguishing `docker save`/`load` from `docker export`/`import`

In the **Container Image Structure, Layers, and Filesystems** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. When transferring container data between machines or creating an image from an existing filesystem, you must choose the right pair of Docker commands.

The two command pairs serve different purposes:

- **`docker save` and `docker load`** package, transfer, and restore **images**. The archive preserves image structure, layers, and metadata needed to use the image after loading.
- **`docker export` and `docker import`** export a **container's** filesystem as a tar archive and create a new image from that filesystem. This process flattens the filesystem and does not preserve full layer history or original image configuration.

Keep the target object in mind: `save`/`load` operate on images; `export`/`import` operate on a container's filesystem. Picking the right pair prevents losing metadata, mismatching archive formats, or overlooking data stored in volumes.

## 1. Distinguish Images from Containers Before Backing Up

An image is an immutable template consisting of filesystem layers plus configuration such as default command, environment, user, working directory, and other metadata. A container is an instance created from an image, with its own writable layer and possibly volumes or bind mounts attached to its filesystem.

When a container runs, the filesystem view is typically the result of merging read-only image layers with the container's writable layer. Volumes or bind mounts can overlay a directory inside that view and store data elsewhere.

```mermaid
flowchart TD
    A[Image] --> B[Container]
    A --> C[Image layers + image config]
    B --> D[Writable layer]
    B --> E[Mounted volume / bind mount]
    C --> F[docker save / docker load]
    D --> G[docker export]
    E -. Volume contents are not packaged .-> G
    G --> H[Filesystem tar]
    H --> I[docker import]
    I --> J[New image]
```

| Object | What it contains | Handled by |
| --- | --- | --- |
| Image | Layers, config, and image metadata | `docker save`, `docker load` |
| Container | Base image, writable layer, and container filesystem state | `docker export` to export the visible filesystem |
| Volume/bind mount | Data mounted outside the container's writable layer | Back up separately with suitable tools; do not rely on `docker export` |

## 2. `docker save`: Packaging an Image into an Archive

`docker save` creates an archive containing an image for storage or transfer to another host. The archive preserves image contents, required layers, and image metadata, including tag information saved in the archive. If multiple images are specified, the command can pack multiple images into a single archive.

Basic syntax:

```bash
docker save -o images.tar nginx:alpine
```

Or save multiple images at once:

```bash
docker save -o lab-images.tar nginx:alpine redis:7-alpine
```

Where:

- `-o` or `--output` specifies the output archive file.
- Trailing arguments are image names or references present in the local image store.
- The command packages images, not the live changing filesystem of a specific container.

If an image has multiple layers, the archive includes the layers required to reconstruct the image. Images sharing layers can leverage shared content during packaging. When loading the archive into another Docker Engine, the engine can reuse existing layers and add only missing contents.

`docker save` is appropriate when you need to:

- Transfer built images to a host without direct registry connectivity.
- Store an image release for later deployment or recovery.
- Distribute a set of images for classrooms, test environments, or hosts on restricted networks.
- Preserve image config, layers, and tags so containers can run consistently on another host.

## 3. `docker load`: Restoring Images from an Archive

`docker load` reads an archive created by `docker save` and imports the images into Docker Engine's local image store. Tags stored inside the archive are restored as well.

```bash
docker load -i images.tar
```

Or provide a full path:

```bash
docker load --input ./lab-images.tar
```

After loading, inspect the image:

```bash
docker image ls
docker image inspect nginx:alpine
```

The restored image can run just like an image pulled from a registry:

```bash
docker run --rm -d \
  --name web-from-archive \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

`docker load` does not restore running containers, container writable layers, networks, volumes, or other runtime objects. It only loads images into the image store. To restore a full application, recreate containers using your deployment configuration and reattach volumes or separately backed-up data.

## 4. `docker export`: Exporting a Container's Filesystem

`docker export` creates a tar archive from a container's filesystem. The exported content is a flattened view of the container filesystem, combining contents from image layers and changes in the writable layer at export time. This archive is not an image archive created by `docker save`.

Syntax:

```bash
docker export -o container-rootfs.tar my-container
```

You can export a running or stopped container. If the application is actively writing files during export, contents may shift mid-operation; for data requiring consistency, stop or quiesce the application before exporting. For databases, use the database's native dump or backup mechanism to ensure logical consistency.

### Export Does Not Back Up Volume Contents

Critically, `docker export` does not export contents of volumes mounted into the container. If a volume is mounted over a directory that originally held files in the image, the exported archive captures whatever lies beneath the mount point in the container's filesystem, not the contents inside the volume.

For instance, a container mounts a volume at `/var/lib/postgresql/data`. Database files residing inside that volume will not be included in `container-rootfs.tar`. Therefore, `docker export` is not a method for backing up databases or persistent data.

### Does Export Preserve Layers and Build History?

No. `docker export` creates a flattened filesystem tar. It does not preserve original layer boundaries, Dockerfiles, build history, image tags, complete image configuration, or layer metadata. Runtime details such as networks, port mappings, restart policies, and volume declarations are also omitted from any deployment configuration.

## 5. `docker import`: Creating a New Image from a Filesystem Tar

`docker import` reads a tar archive containing a filesystem and creates a new image. The archive source is typically a file produced by `docker export`, though it can be any compatible tarball or supported URL.

Basic syntax:

```bash
docker import container-rootfs.tar local/web-rootfs:1.0
```

Then inspect the new image:

```bash
docker image inspect local/web-rootfs:1.0
docker image ls local/web-rootfs
```

An image created via `docker import` does not automatically restore the original image's or container's configuration. Settings such as `CMD`, `ENTRYPOINT`, `ENV`, `USER`, `WORKDIR`, `EXPOSE`, `VOLUME`, and `HEALTHCHECK` may no longer be set as before. You must redeclare needed settings during import or build a new image with a Dockerfile.

You can use the `--change` option to apply certain configuration instructions when creating the image:

```bash
docker import \
  --change 'WORKDIR /app' \
  --change 'ENV APP_MODE=lab' \
  --change 'CMD ["sh"]' \
  container-rootfs.tar \
  local/app-rootfs:1.0
```

Supported instructions for `--change` depend on the Docker CLI; consult your version's help output via `docker import --help`. For applications requiring reproducible builds, a Dockerfile is typically clearer and easier to review than importing an existing filesystem.

## 6. Direct Comparison of the Four Commands

| Criterion | `docker save` | `docker load` | `docker export` | `docker import` |
| --- | --- | --- | --- | --- |
| Input object | Image | Image archive | Container | Filesystem tar or compatible source |
| Output | Image archive | Image in local store | Filesystem tar | New image |
| Preserves original image layers | Yes | Yes, restored | No, filesystem is flattened | Does not restore original layers |
| Preserves image config and metadata | Yes | Yes | No | Only config added during import |
| Preserves original image tags | Yes, inside archive | Restores tags from archive | No | Can assign a new `repository:tag` |
| Includes container writable layer | No | No | Yes, in exported filesystem | Imported filesystem contents become new image contents |
| Includes volume data | No | No | No | Only if data was packaged into a separate tar |
| Typical purpose | Transfer images | Load images | Export container filesystem | Create image from filesystem tar |

The two command pairs are not direct drop-in replacements for each other:

```mermaid
flowchart LR
    A[Image] -->|docker save| B[Image archive]
    B -->|docker load| C[Image]
    D[Container filesystem] -->|docker export| E[Rootfs tar]
    E -->|docker import| F[New image]
```

## 7. Workflow: Transferring Images Between Hosts with `save`/`load`

Suppose a build machine holds `team/catalog-api:2.1` and the deployment host cannot pull directly from a registry.

**On the build host**, inspect the image and save an archive:

```bash
docker image inspect team/catalog-api:2.1
docker save -o catalog-api-2.1.tar team/catalog-api:2.1
```

You can compress the archive to shrink transfer size:

```bash
gzip -k catalog-api-2.1.tar
```

The `-k` flag retains the original tar file in `gzip` environments that support it. If using PowerShell or another compression tool, pick a format the target host can decompress.

**Transfer** `catalog-api-2.1.tar` or its compressed archive to the target host over an authorized channel. Generate a checksum to detect transfer corruption:

```bash
sha256sum catalog-api-2.1.tar
```

On the destination host, verify the checksum against the value communicated via a trusted channel, then load the image:

```bash
docker load -i catalog-api-2.1.tar
docker image ls team/catalog-api
```

Finally, create containers from the loaded image using the appropriate deployment config. If the archive is gzip-compressed, decompress it first or stream decompression into `docker load` using syntax suitable for your shell:

```bash
gzip -dc catalog-api-2.1.tar.gz | docker load
```

Checksums only detect whether a file was altered relative to a reference checksum; they do not authenticate the sender. For critical images, combine trusted transfer channels, signatures, or provenance verification per organizational policy.

## 8. Workflow: `export`/`import` When Creating an Image from a Container Filesystem

Occasionally, you may want to create an image from the filesystem of a directly modified container. This is rarer than building images from Dockerfiles, though it is instructive for understanding the difference between a filesystem and image metadata.

Example creating a temporary Alpine container, adding a file to its writable layer, and exporting:

```bash
docker create --name rootfs-demo alpine:3.20
docker start rootfs-demo
docker exec rootfs-demo sh -c 'mkdir -p /opt/lab && echo "created in container" > /opt/lab/info.txt'

docker export -o rootfs-demo.tar rootfs-demo
```

Import the filesystem as a new image:

```bash
docker import \
  --change 'CMD ["sh"]' \
  rootfs-demo.tar \
  local/rootfs-demo:1.0
```

Run the new image and check the file:

```bash
docker run --rm local/rootfs-demo:1.0 \
  sh -c 'cat /opt/lab/info.txt'
```

The file created in the container's writable layer was present in the filesystem tar and thus appears in the new image. However, the new image lacks the full config, layer history, and metadata of `alpine:3.20`; the example added `CMD` via `--change` to supply a simple default command.

Once finished, clean up the temporary container:

```bash
docker rm -f rootfs-demo
```

Never use this example to back up a running database or data inside volumes. For those cases, back up the volume or use the application's native backup tool.

## 9. Volume Data Must Be Backed Up Separately

Because `docker export` excludes volume contents, choose a backup approach suited to the data type. For a named volume called `db-data`, you can create a tar archive using a helper container mounting the volume read-only:

```bash
docker run --rm \
  --mount source=db-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)",target=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/db-data.tar.gz .
```

This command illustrates archiving volume contents into a compressed file in the host's current working directory. Ensure the volume is not actively changing during backup when strict consistency is required. For live databases, prefer native database dump/backup tools or pause/freeze writes following proper procedures.

To restore into a new named volume:

```bash
docker volume create db-data-restored

docker run --rm \
  --mount source=db-data-restored,target=/target \
  --mount type=bind,source="$(pwd)",target=/backup,readonly \
  alpine:3.20 \
  sh -c 'tar -C /target -xzf /backup/db-data.tar.gz'
```

Then configure the database container to use `db-data-restored` and verify file ownership matches the UID/GID expected by the database image. Never mount a backup archive volume into a running container without understanding permission and data consistency implications.

## 10. Choosing Commands Based on Your Goal

| Goal | Suitable approach | Reason |
| --- | --- | --- |
| Move an image from a build machine to an offline host | `docker save` then `docker load` | Preserves layers, config, and image tags |
| Archive an image for later redeployment | `docker save` | Archive holds a reloadable image |
| Export a container's current filesystem for inspection | `docker export` | Captures flattened filesystem including writable-layer changes |
| Create a new image from a root filesystem tar | `docker import` | Builds an image from a filesystem archive |
| Back up a database in a named volume | Native backup or separate volume backup | `export` omits volume data from the tar |
| Migrate a complete application between environments | Image archive + deployment config + data backup | Images omit container runtime state and persistent data |
| Preserve build history and reproducibility | Dockerfile and image registry; optionally store image archives | `import` does not keep original build history |

If your goal is distributing applications, prefer building reproducible images from Dockerfiles, storing images in a registry, and deploying by tag/digest. `save`/`load` is handy for transporting images when an archive file is needed. `export`/`import` serves specialized filesystem tasks rather than standard image release workflows.

## 11. Common Errors and Misconceptions

**Using `docker load` with a file created by `docker export`.** The two files have different archive structures. `docker load` expects an image archive; a filesystem tar from `docker export` must be passed to `docker import`.

**Using `docker import` with an archive created by `docker save`.** An image archive already holds image structure and metadata. Use `docker load` to restore it; `docker import` reads a filesystem tar to build a new image rather than unpacking an image archive properly.

**Assuming `docker export` is a full container backup.** It exports only the filesystem and omits volume data, runtime config, networks, port mappings, and process state. Back up each resource type according to its purpose.

**Assuming `docker save` captures a running container.** `save` packages only the image. New files written to a container's writable layer after the image was built are not included in the image archive.

**Importing an image and expecting default commands to match the old image.** `import` does not automatically keep original settings like `CMD`, `ENTRYPOINT`, `ENV`, `USER`, or `WORKDIR`. Re-add them using `--change` or write a new Dockerfile.

**Using `export` to back up a live database actively writing data.** Beyond skipping volumes, exporting while a filesystem changes may fail to produce a consistent application snapshot. Use native backups or quiesce writes according to proper procedures.

**Assuming an archive transferred successfully is safe.** Verify checksums to catch transfer corruption, and verify signatures/provenance when you must confirm the archive came from a trusted publisher.

## Conclusion

`docker save` and `docker load` are the command pair for packaging, transferring, and restoring images while preserving layers, configuration, and tags. `docker export` and `docker import` are the command pair for exporting a container's filesystem as a tar and creating a new image from that filesystem; they flatten contents and do not preserve full original metadata or image history.

When moving images across machines, use `save`/`load`. When you need a container's current filesystem or want to turn a rootfs tar into an image in a specialized scenario, use `export`/`import`. Always back up volumes separately—especially for databases—and remember that neither an image archive nor a filesystem tar replaces deployment configuration, data backups, and provenance verification.
