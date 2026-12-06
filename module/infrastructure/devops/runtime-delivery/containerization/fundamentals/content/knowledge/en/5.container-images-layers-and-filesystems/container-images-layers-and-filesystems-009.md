# Layer Sharing Across Multiple Images and Interpreting Disk Usage

Multiple container images can reference the same filesystem layer. Engines and registries leverage content addressing for layers to store and transfer shared data only once within their respective stores. Consequently, the total size obtained by summing each image's displayed size is often larger than the actual disk space those images uniquely occupy on disk.

To interpret disk usage accurately, distinguish an image's logical size, shared layers, layers unique to that image, container writable layers, build caches, volumes, and log data. These numbers describe different storage areas; do not sum or compare them without understanding the scope of measurement.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, and runtimes, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Understanding layer sharing helps optimize download volume, deployment speed, and storage costs when operating multiple services.

## 1. Why Can Multiple Images Share Layers?

An image is typically built from a base image plus filesystem changes added across build steps. The image manifest references an ordered list of layers. Each layer has a digest identifying its byte content. When two images reference the same layer blob with a matching digest and compatible media type, a registry or engine can recognize that they represent identical content.

For example, two Java services sharing the same Java runtime base image:

~~~dockerfile
# Dockerfile for service-orders
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY orders.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

~~~dockerfile
# Dockerfile for service-billing
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY billing.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Both images can reference the base image's layers while each having its own application layer. When pulling both images onto the same Docker Engine, existing base layers can be reused; the engine only needs to download missing layers.

Conceptual diagram:

~~~mermaid
flowchart TB
    subgraph Orders["Image service-orders"]
        O3[Layer orders.jar]
        O2[Layer metadata / app path]
        O1[Layer Java runtime]
    end
    subgraph Billing["Image service-billing"]
        B3[Layer billing.jar]
        B2[Layer metadata / app path]
        B1[Layer Java runtime]
    end
    O3 --> O2 --> O1
    B3 --> B2 --> B1
    O1 --- B1
~~~

In the diagram, both images can share the Java runtime layer content. Layers containing service-specific artifacts remain stored independently. The illustration shows reference relationships only; actual layer counts depend on the Dockerfile, base image, builder, and image format.

### 1.1. Digests and Content-Addressed Storage

Digests are computed from object content. When two manifests reference a layer with the same digest, clients can determine they need the same blob. Registries typically store blobs by digest within their repository/storage scope, while engines can use a content store or snapshot mechanism to avoid storing duplicate copies of existing content.

Sharing can occur in several places:

- **Registry:** multiple tags or image manifests can reference the same layer blob. The registry can store the blob once and serve many downloads.
- **Docker Engine on a single host:** multiple local images can share downloaded or built layers.
- **Build cache:** builders can reuse outputs of build steps when inputs and cache keys match. This is a caching mechanism related to layers, though not identical to two images referencing the same layer.

Layer sharing does not mean every machine in a cluster automatically shares a single physical copy. Each host maintains its own content store and storage area unless a specific storage architecture provides shared storage. Having the same digest on two hosts does not reduce disk usage on the first host merely because the second host also has that layer.

### 1.2. When Are Layers Not Shared?

Two layers can only be reused as the same blob when their content identifiers match. If a layer changes by even a single byte, its digest changes and it becomes distinct content. Common situations causing layers to differ:

- Two images use different versions of a base image.
- A Dockerfile adds or updates files in a layer.
- A build produces non-deterministic output or varying timestamps/metadata.
- Tools produce layers with different compression or media types, causing distributed blobs to have different digests.
- Images are built from different inputs, dependencies, or target platforms.

A new image does not necessarily require re-downloading every layer. If the base stays unchanged, layers with matching digests can still be reused; only changed portions need downloading or storing.

## 2. Relationship Among Image Layers, Container Writable Layers, and Volumes

Image layers are generally managed as read-only content. When creating a container, the engine combines image layers with a dedicated writable layer for the container. On copy-on-write storage drivers like OverlayFS, the writable layer records container changes while underlying image layers act as the base.

| Component | Role | Typical lifecycle |
|---|---|---|
| Image layers | Base filesystem of the image | Persist while the image or related content remains referenced |
| Container writable layer | Stores changes generated while the container runs | Tied to container; usually lost when container is removed |
| Volume | Stores data needing to persist independently of containers | Independent lifecycle; must be managed and removed separately |
| Bind mount | Mounts a host path into the container | Data belongs to the host filesystem |
| Build cache | Stores intermediate results to speed up builds | Managed by builder; can be pruned by cache policies |
| Container logs | Stores logs per logging driver and configuration | Depends on logging driver, rotation policy, and log destination |

This distinction is critical when investigating disk usage. Image size does not include data an application writes to volumes, bind mounts, or external logging systems. Likewise, removing an image does not delete volumes.

### 2.1. Copy-on-Write and Container Writable Layers

With OverlayFS, read-only layer directories can be stacked as lower directories; each container has an upper directory for writing changes. When a process modifies an existing file from a read-only layer, the storage driver may need to copy that file up to the writable layer before updating it. When deleting a lower-layer file, whiteout mechanisms hide the file from the merged filesystem.

This has an important consequence: writable layer size is not solely the total bytes actively added by the application. Editing a large file can trigger copy-up; metadata and filesystem operations also affect usage. Consequently, container size is a helpful indicator, not a flawless measurement of newly generated business data.

If an application writes data that must be retained long-term, use a volume or suitable storage service. Do not rely on the writable layer for durable data because it is bound to the container's lifecycle.

### 2.2. Image Layers Are Not Build Cache

Build cache stores outputs of build steps to reuse during rebuilds. Image layers are components of a packaged image referenced in its manifest. Both mechanisms can share content or rely on the same data, yet their lifecycles and size accounting differ.

For instance, a build step downloading dependencies may reside in build cache without appearing in the final image if a multi-stage build discards intermediate files. Conversely, a runtime layer present in a published image can be shared across many other images even if the build cache step that created it is gone.

When analyzing disk usage, examine build cache separately from images and containers. Clearing build cache can slow down subsequent builds; removing images does not necessarily clear all build cache.

## 3. Displayed Image Sizes Can Be Misleading

An image is composed of multiple layers. When a tool displays an image's size, the number typically reflects the sum of logical sizes of the layers in that image. If a layer is shared by multiple images, that layer's size still appears in each image's individual total when listed separately.

Illustrative example:

| Image | Shared base layer | Unique layer | Displayed logical size |
|---|---:|---:|---:|
| `orders:1.0` | 300 MB | 80 MB | 380 MB |
| `billing:1.0` | 300 MB | 60 MB | 360 MB |
| `catalog:1.0` | 300 MB | 100 MB | 400 MB |

Summing the logical sizes of all three images yields 1,140 MB. Yet if the 300 MB base layer is stored only once on the host, the unique image content totals roughly 540 MB (300 MB base + 80 MB + 60 MB + 100 MB), excluding metadata, filesystem overhead, and other storage components.

The figures in the table only illustrate the calculation. Actual sizes depend on layer compression, the storage driver, the filesystem, and tool reporting.

### 3.1. Logical Size, Shared Size, and Unique Size

Three concepts to distinguish:

- **Image logical size:** sum of the sizes of layers referenced by the image as reported by the tool.
- **Shared size:** portion of layer content the image shares with other images within the scope of the engine or reporting tool.
- **Unique size:** portion of content belonging exclusively to that image, excluding shared portions as accounted by the tool.

When calculating total usage for a set of images, do not double-count shared size. However, shared/unique metrics represent how the engine classifies layers it manages; they do not necessarily equal exact physical blocks allocated on the storage device.

### 3.2. Logical Size Does Not Always Equal Physical Blocks

An engine may report layer sizes in logical bytes or blob sizes. Meanwhile, the filesystem and storage backend manage blocks, inodes, metadata, sparse files, compression, reflinks, or copy-on-write in their own ways. Therefore:

- Logical size may be larger or smaller than allocated block usage.
- Multiple layers sharing content do not necessarily align with naive `du` tool calculations.
- OverlayFS can maintain multiple layer directories and metadata that cause direct disk measurements to differ from CLI numbers.
- Logs, volumes, caches, and temp files can reside in different locations.

To understand actual disk consumption, combine Docker metrics with host filesystem usage and identify the active Docker data root and logging/storage drivers.

## 4. Reading Disk Usage with Docker Commands

### 4.1. Listing Images and Logical Sizes

~~~bash
docker image ls
~~~

This command lists repository, tag, image ID, creation time, and size. The displayed size per image is usually the total logical size of its layers. When multiple images share layers, summing the `SIZE` column across all rows double-counts shared layers.

You can filter by repository or tag to compare versions:

~~~bash
docker image ls registry.example.com/team/orders
docker image ls --digests
~~~

Tags and digests identify images; listed sizes help spot abnormally large images. Never use the `SIZE` column alone to conclude total disk space occupied by images on a host.

### 4.2. Viewing Overview and Details with `docker system df`

The first command to run when checking how much space Docker Engine uses:

~~~bash
docker system df
~~~

Output summarizes usage across categories such as images, containers, local volumes, and build cache. The `RECLAIMABLE` column indicates what Docker estimates can be freed under current conditions; this is an estimate over Docker-managed objects, not an automatic recommendation to delete.

For more detail:

~~~bash
docker system df -v
~~~

In verbose mode, Docker can display columns like `SIZE`, `SHARED SIZE`, `UNIQUE SIZE`, and the number of containers referencing each image. These columns help distinguish shared layers from image-specific content. Exact output columns may vary by Docker Engine/CLI version and image store type; read the actual headers in your environment.

Illustrative interpretation:

| Image | SIZE | SHARED SIZE | UNIQUE SIZE | Interpretation |
|---|---:|---:|---:|---|
| `orders:1.0` | 380 MB | 300 MB | 80 MB | 300 MB shared, 80 MB unique |
| `billing:1.0` | 360 MB | 300 MB | 60 MB | 300 MB shared, 60 MB unique |

Values are illustrative only. If the engine reports an image is in use by a container, that portion generally cannot be reclaimed by removing the image while the reference remains.

### 4.3. Inspecting Container Writable Layers

To inspect container writable layer sizes:

~~~bash
docker ps --size
~~~

This lists running containers and their writable layer sizes. Depending on CLI version, virtual size may also be displayed. The writable layer reflects changes in the container filesystem as reported by the storage driver; it excludes data in volumes or bind mounts.

For a specific container, request size metrics from the engine:

~~~bash
docker inspect --size container-name
~~~

In the inspect output, `SizeRw` and `SizeRootFs` fields may appear:

- **SizeRw:** size of the container's writable layer.
- **SizeRootFs:** root filesystem size reported by the engine, generally encompassing image layers plus the writable layer.

These are metrics provided by the engine/storage backend; do not treat `SizeRootFs` as exclusive disk blocks consumed by the container when layers are shared.

### 4.4. Checking Storage Driver and Docker Data Root

When Docker numbers differ from host filesystem numbers, inspect how the engine stores data:

~~~bash
docker info
~~~

In the output, examine `Storage Driver` and `Docker Root Dir`. The active storage driver or image store affects how layers and snapshots are stored. On Linux, the default data directory typically lives under `/var/lib/docker`, though it can be reconfigured; do not assume the default path is always in use.

To check filesystem capacity containing the Docker data root:

~~~bash
df -h
~~~

Administrators can use system tools like `du` to inspect data directories after confirming the exact `Docker Root Dir`. However, engine internal directories follow their own structure and lifecycle. Never delete, move, or manually edit files inside the data root to free space; use Docker commands or supported storage management tools.

## 5. Other Sources of Disk Usage to Account For

Images are not the only source filling a host disk. A small container can generate massive log data; volumes can hold large databases; build caches grow with repeated builds.

| Source | How to inspect | Notes |
|---|---|---|
| Image layers | `docker image ls`, `docker system df -v` | Can be shared across multiple images |
| Container writable layer | `docker ps --size`, `docker inspect --size` | Does not represent volume data |
| Volumes | `docker volume ls`, `docker system df -v` | Data has an independent lifecycle; requires backups |
| Build cache | `docker system df -v`, corresponding builder tools | Clearing cache can slow subsequent builds |
| Container logs | Logging driver, log rotation settings, log location | Can grow rapidly if unbounded |
| Bind mounts | `df`, `du` on host filesystem | Data resides on host paths |

Some logging drivers ship logs externally; others store them locally. Log volume and rotation depend on the driver and configuration. Similarly, volume data may live on local filesystems, storage plugins, or remote storage systems.

### 5.1. Volumes and Bind Mounts

Docker-managed volumes can be attached to multiple containers. Removing a container does not delete a volume. This keeps data persistent across container replacements, while also meaning volume usage is excluded from image size.

~~~bash
docker volume ls
docker volume inspect volume-name
~~~

Bind mounts point directly to host paths. Their usage counts against the filesystem holding that host path rather than the container's writable layer. When an application writes large files to a bind mount, `docker ps --size` may stay tiny even as the host disk fills rapidly.

### 5.2. Build Cache

Build cache stores intermediate outputs to speed up builds. BuildKit and Buildx can manage separate caches per builder. With Buildx, inspect cache usage via:

~~~bash
docker buildx du
~~~

Results depend on the active builder and cache backend. Caches may hold data absent from the final image. When freeing disk space, weigh rebuild times against the team's cache retention policy.

## 6. Optimizing Layer Sharing and Reducing Disk Usage

### 6.1. Use Standardized, Controlled Base Images

When multiple services use the same runtime and platform, standardizing on a shared base image increases layer reuse. Choose explicit versions, update on schedule, and pin digests when reproducibility matters. Avoid relying solely on floating tags like `latest` to ensure teams build on identical base content.

When updating a base image, dependent child images may need rebuilding. If the new base content has a different digest, the engine stores new layers; old layers may still be needed by older retained images.

### 6.2. Order Dockerfiles to Maximize Cache Hits

Place steps that change infrequently before steps that change often. For example, copy dependency manifests and install dependencies before copying full application source code. When source code changes, the builder can reuse the dependency installation step if its inputs did not change.

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

# Dependency manifests typically change less often than source code
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Frequently changing source code is copied later
COPY src ./src
CMD ["node", "src/server.js"]
~~~

This example illustrates cache ordering. Correctness still depends on the application and actual build steps; if dependencies change, the installation step must re-run.

### 6.3. Use Multi-Stage Builds

Multi-stage builds separate the compilation environment from the final runtime image. Compilers, SDKs, build packages, and intermediate files stay in build stages and never enter the runtime image.

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build stages and runtime stages can use completely different layers. The final image contains only what is copied into the final stage, making it substantially smaller than an image carrying full SDKs and build tools. Build cache for earlier stages can still persist separately without entering the published image.

### 6.4. Avoid Creating Unnecessary Layers

Each layer-creating instruction adds objects and metadata. More importantly, temporary files created in one layer and deleted in a later layer can still remain in the earlier image layer. When downloading and extracting packages, install and clean caches in the same build step where appropriate.

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
~~~

This example targets Debian/Ubuntu base images. For Alpine or other operating systems, use the matching package manager. Do not blindly chain commands if doing so hurts Dockerfile readability, testing, or maintainability.

### 6.5. Distinguish Image Optimization from Runtime Data Optimization

Shrinking an image does not solve volume, log, or writable layer growth. Optimize each source separately:

- Image: select an appropriate minimal runtime, use multi-stage builds, and strip unnecessary tools and temp files.
- Writable layer: avoid writing durable data inside containers; manage application temp files and caches.
- Volumes: define retention, backups, quotas, and data cleanup workflows.
- Logs: configure rotation, size limits, and retention; ship logs to a centralized system if appropriate.
- Build cache: set cache retention policies aligned with build frequency and disk capacity.

## 7. Controlled Disk Cleanup

Before cleaning up, review overall metrics and identify what is growing:

~~~bash
docker system df
docker system df -v
docker image ls
docker ps --size
docker volume ls
docker buildx du
~~~

After identifying unused objects that satisfy retention policies, consider appropriate prune commands. Prune commands can remove data teams still need for rollbacks or fast builds; verify the exact scope of each command before running it.

Examples of commands with different scopes:

~~~bash
# Remove dangling images as defined by Docker
docker image prune

# Remove images not referenced by any container
docker image prune -a

# Clean build cache beyond default retention policies
docker builder prune
~~~

`docker system prune` has a broader scope, removing stopped containers, unused networks, dangling images, and build cache; depending on flags, it can also include all unused images or volumes. Never prune indiscriminately simply because a number looks big. Verify references, backup policies, rollback needs, and CI/CD pipeline impact before confirming deletion.

Never manually delete files inside the Docker data root or layer directories. The engine manages metadata and cross-object references; direct file deletion can corrupt the image store or desynchronize the engine.

## 8. Example Analysis of a Multi-Image Host

Suppose a host runs three services: `orders`, `billing`, and `catalog`. All three images share a Java runtime base while carrying unique artifacts. `docker image ls` shows individual logical sizes of 380 MB, 360 MB, and 400 MB. Simply adding them gives 1,140 MB.

Running `docker system df -v` reports 300 MB of shared layers and unique portions of 80 MB, 60 MB, and 100 MB respectively. The image content counted under that breakdown totals 540 MB. If the host also holds older images, build caches, writable layers, volumes, and logs, total Docker disk usage will exceed 540 MB.

Investigation workflow:

1. Run `docker system df` to determine whether images, containers, volumes, or caches consume the most space.
2. Run `docker system df -v` to see which images share layers and what is unique.
3. Run `docker ps --size` to spot containers with unexpectedly growing writable layers.
4. Check volumes and bind mounts if host disk usage rises while writable layers stay small.
5. Inspect logging drivers, log rotation, and build caches if other sources do not explain the growth.
6. Cross-check with `df -h` on the filesystems holding the Docker data root and mount paths.
7. Prune only objects confirmed to be unneeded after evaluating rollback, backup, and build impacts.

This workflow avoids falsely assuming total image disk usage equals the sum of `SIZE` lines in `docker image ls`, as well as assuming image content accounts for all disk space used by Docker Engine.

## 9. Common Misconceptions

**"Summing `SIZE` across all images gives total image disk usage."** Individual image sizes include shared layers. Use `docker system df -v` to see shared and unique sizes.

**"Removing an image deletes all layers it references."** Layers may still be referenced by other images or retained by the engine for related objects. The engine reclaims them only when appropriate references disappear.

**"The writable layer contains all container data."** Writable layers exclude volume and bind mount data; logs may also be stored elsewhere depending on the logging driver.

**"Build cache and image layers are the same thing."** Build cache stores intermediate results for builds. Image layers are components referenced by an image manifest. They are related, yet their lifecycles and accounting differ.

**"Docker-reported size always equals allocated filesystem blocks."** Engine metrics reflect logical sizes or content classification; filesystems handle metadata, block allocation, sparse files, and storage mechanisms separately.

**"You can delete files in `/var/lib/docker` to free disk space."** That directory is engine-managed. Manual deletion can corrupt the image store or metadata; use supported Docker management commands.

**"Layers shared on one host are automatically shared across all hosts."** Local sharing applies only within that engine's content store. Other hosts must pull layers or use a dedicated shared storage/distribution mechanism.

## 10. Disk Capacity Operations Checklist

When monitoring container engine disk capacity, maintain these practices:

- Regularly review `docker system df` and track trends over time.
- Use verbose mode to separate shared size from unique size when comparing images.
- Monitor writable layers to catch applications writing unexpected data.
- Measure volumes, bind mounts, logs, and build caches separately.
- Standardize base images and dependency versions to maximize layer reuse.
- Structure Dockerfiles for cache efficiency, use multi-stage builds, and strip unnecessary files from final images.
- Manage retention for older images to support rollbacks without unbounded growth.
- Set backup, retention, and quota policies for volumes and logs.
- Run prune commands deliberately after identifying targets and verifying references.
- Never manually edit or delete internal data inside the Docker data root.

Layer sharing reduces storage and transfer volume when multiple images share a common foundation. To manage disk capacity accurately, separate logical image size from shared/unique size, writable layers, volumes, logs, and build caches. Combining Docker metrics with host filesystem measurements lets operators pinpoint real disk consumers, optimize images, and reclaim space safely without losing critical data or needed releases.
