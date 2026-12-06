# Distinguishing Image Transfer Size Over a Registry from Disk Size

## 1. Objectives and Scope

When building and deploying containers, an image is often referred to by a single size figure. However, the number displayed on a registry, the amount of data transferred over the network, and the disk space an image consumes on a runtime host can differ substantially. Without distinguishing these measurements, operations teams can easily misestimate pull times, required disk capacity, or storage costs.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, focusing on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while learners also practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Understanding image size connects three stages: how an image is packaged and compressed for distribution, how layers are stored and unpacked on a host, and how containers generate additional data in writable layers or volumes.

This lesson distinguishes the following quantities:

- **Blob size transferred via registry:** byte count of distributed layer content, typically compressed data.
- **Unpacked filesystem content size:** total logical size of files across the layers.
- **Storage usage on the host:** actual disk space consumed by the content store, snapshotter, writable layers, volumes, logs, and caches on the storage device.
- **Actual download volume:** bytes that must be fetched during a pull, depending on already-present layers, selected platform manifest, and distribution mechanism.

These metrics are related, yet they cannot be used interchangeably.

## 2. Images Consist of Manifest, Config, and Layers

An OCI image consists of objects linked via descriptors and digests. For an image manifest, the primary components are:

- **Manifest:** holds descriptors pointing to the image config and layers.
- **Image config:** describes default image configuration, build history, and the list of DiffIDs for uncompressed filesystem layers.
- **Layer blobs:** packaged filesystem data, typically tar archives that may be compressed with gzip or zstd.
- **Image index:** may point to multiple manifests for different platforms, such as Linux AMD64 and Linux ARM64.

A layer descriptor has `size` and `digest` fields identifying the distributed blob. For compressed layers, the descriptor's `size` and `digest` correspond to the compressed blob stored in the registry. Inside the image config, `rootfs.diff_ids` records digests of uncompressed layer contents as tar streams. Hence, the distributed blob digest and the DiffID in config do not necessarily match.

Conceptual diagram:

~~~mermaid
flowchart TD
    I["OCI image index (if multi-platform)"] --> M["Image manifest for platform"]
    M --> C["Image config"]
    M --> L1["Layer blob 1: tar + compression"]
    M --> L2["Layer blob 2: tar + compression"]
    M --> L3["Layer blob 3: tar + compression"]
    C --> D["rootfs.diff_ids: uncompressed layer digests"]
~~~

Layers are stacked in order to form the final filesystem. A layer can add, modify, or delete paths relative to the preceding layer. An image is a logical structure of layers and metadata, not a full host machine clone.

## 3. What Is the Registry Transfer Size?

### 3.1. Compressed Blobs and Transferred Bytes

Registries distribute blobs referenced in the manifest. For compressed layers, the blob size is the compressed data size. This closely approximates the amount of data downloaded for a layer when the target host does not yet have that blob.

For example, a layer with 100 MB of logical filesystem content may compress down to a 35 MB blob. If the destination machine lacks that layer, the registry sends roughly 35 MB of blob data (excluding protocol overhead, headers, TLS, retries, and auxiliary transfers). Once unpacked, the layer yields 100 MB of filesystem content.

Compression ratios depend on content:

- Text files, JSON, sample logs, and libraries with repetitive patterns generally compress well.
- Already compressed files such as JPEG, MP4, ZIP, or certain binary artifacts shrink very little when compressed again.
- Images with repeated or shared structures benefit from layer sharing and caching.
- Compression algorithms and levels chosen at build time impact blob size, CPU time for compression/decompression, and runtime compatibility.

### 3.2. Not Every Pull Downloads the Entire Image

A pull only needs to fetch blobs missing from the host's content store or not already supplied by a suitable snapshotter. When multiple images share a layer with an identical digest, that layer can be reused. When updating an image, the host typically downloads only new or changed layers relative to locally stored content.

Actual downloaded volume therefore depends on:

- The manifest selected for the target host's architecture and operating system.
- Layers already present in the local content store.
- Blob digests and content reuse across images.
- Lazy-pull or on-demand fetching mechanisms if supported by the snapshotter/runtime.
- Retries, concurrent download streams, and protocol overhead.

Never treat an image's total logical size as a direct forecast of network traffic for every pull.

### 3.3. Multi-Platform Images

A tag may point to an image index containing manifests for multiple platforms. During a pull, the client usually selects the manifest matching the target machine's OS and architecture. Consequently, downloaded blob volume for Linux AMD64 can differ from Linux ARM64.

When comparing image sizes, clarify whether you are comparing one specific platform manifest or the entire image index. Tools or registry UIs may display sizes differently: a single platform, a sum across platforms, or per manifest. Inspect manifest details rather than assuming one number represents every architecture.

## 4. Unpacked Content Size

Once layer blobs are downloaded, the image service or snapshotter prepares the filesystem for container use. In common implementations, layer data is unpacked into files and directories, and layers are stacked in order.

Unpacked logical filesystem size is usually larger than compressed blobs. This gap can be substantial for layers containing text, packages, or highly compressible libraries. Conversely, for pre-compressed data, the two numbers may be close.

A layer's logical size is also not identical to the actual blocks allocated on disk. For example:

- Filesystems have their own block sizes and metadata overhead.
- Sparse files have large logical sizes while occupying fewer physical blocks.
- Filesystem compression, deduplication, or reflinks change real physical usage.
- Snapshotters may use copy-on-write or custom storage mechanisms instead of copying all data.

Therefore, distinguish **uncompressed layer size**, **filesystem apparent size**, and **allocated disk blocks** when reading metrics.

## 5. Image Disk Usage on the Host

### 5.1. Content Store and Snapshotter

A host may store compressed blobs in a content store while simultaneously maintaining unpacked filesystem representations for the snapshotter to construct container root filesystems. Exact storage depends on the container runtime, snapshotter, and storage configuration.

In some setups, the host retains both original blobs and unpacked data. This means disk consumption can exceed the total downloaded compressed blobs. Certain snapshotters or lazy-pull setups store and fetch data differently, so no fixed multiplier applies to all runtimes.

Snapshotters manage filesystem snapshots. Snapshots can share base data and record only deltas via copy-on-write. This avoids duplicating the whole filesystem per container, though actual disk usage depends on modified files, filesystem block allocation, and how many snapshots exist.

### 5.2. Container Writable Layers

Image layers are generally treated as read-only content. When creating a container, the runtime can add a writable layer to store changes arising during the container lifecycle, such as:

- Log files written by the application into the container filesystem.
- Cache or temporary files.
- Configuration files generated or modified at runtime.
- File copies overwritten via snapshotter copy-up.

With OverlayFS, when a process modifies a file residing in a lower layer, the filesystem may copy up that file to the upper layer before editing. Thus, a tiny content edit can consume space equal to the entire copied-up file, depending on the operation and filesystem behavior.

The writable layer belongs to the container's lifecycle. Removing the container can discard data in that writable layer. Data requiring persistence should be stored on volumes or external storage systems.

### 5.3. Volumes and Data Outside Images

Volumes typically have lifecycles independent of images and containers. When a volume is attached to a container, volume data resides in storage managed by the runtime or storage plugin. Volume capacity must never be mistakenly added to image size.

A container host also requires disk space for:

- Volumes and bind mounts.
- Container logs and system logs.
- Build caches and image download caches.
- Runtime and snapshotter metadata.
- Temp files, application data, and operational artifacts.

When a host runs out of disk space, the cause may be growing logs or volumes even when images have not changed. Capacity management must cover all of these categories.

## 6. Example Size Breakdown Across Stages

Suppose an image has three layers. The following table uses hypothetical numbers to illustrate the difference between compressed blobs and unpacked filesystem content:

| Layer | Example content | Unpacked logical size | Compressed blob via registry |
|---|---|---:|---:|
| Layer 1 | Base runtime and system libraries | 100 MB | 38 MB |
| Layer 2 | Application dependencies | 50 MB | 18 MB |
| Layer 3 | Application artifact and default config | 20 MB | 9 MB |
| **Total** | | **170 MB** | **65 MB** |

If a host has none of these layers and pulls this manifest completely, the blob payload to download is roughly 65 MB, excluding protocol overhead. The unpacked logical filesystem content is 170 MB.

If the runtime retains both compressed blobs and unpacked filesystems, image-related storage can be around 235 MB before metadata, snapshots, and other filesystem overhead. If the runtime retains only one form, uses lazy-pull, or uses a sharing snapshotter, the numbers will differ.

Suppose a container then writes 12 MB to its writable layer and an application volume grows by 40 MB. Total host usage for the workload increases by these amounts, yet 12 MB and 40 MB are not part of the image pushed to the registry.

This example shows how four different numbers can simultaneously be true:

- 65 MB of compressed blobs downloaded from the registry.
- 170 MB of unpacked logical filesystem.
- Roughly 235 MB for blobs plus filesystem if the host stores both representations.
- 287 MB across those components when adding 12 MB writable layer and 40 MB volume, excluding metadata or other overhead.

These numbers are illustrative only. For production sizing, measure on your actual runtime, snapshotter, filesystem, and workload data.

## 7. How Do Shared Layers Affect Disk Usage?

### 7.1. Content Reuse by Digest

Image A and Image B can reference the same base layer. When blob bytes are identical, their digests match. A registry can store a single shared blob, and a host can download and store that blob once and reuse it for both images.

Example:

~~~mermaid
flowchart TD
    R["Registry"] --> B["Base layer: digest X"]
    B --> A["Image A"]
    B --> C["Image B"]
    A --> A1["App A layer"]
    C --> C1["App B layer"]
~~~

If both images share a 38 MB base layer already present on the host, pulling the second image requires downloading only the missing new layers. However, if a layer is rebuilt with different byte contents—even if the files inside look similar—its digest changes and that exact blob cannot be reused.

### 7.2. Do Not Sum Individual Image Sizes to Infer Disk Usage

Suppose image A has a 38 MB base layer and an 18 MB unique layer; image B shares the 38 MB base layer with a 12 MB unique layer. Summing each listed image size yields 56 + 50 = 106 MB. Yet unique blob storage can be just 38 + 18 + 12 = 68 MB if the base layer is shared and stored once.

Distinguish:

- **Per-image virtual/cumulative size:** sum of sizes of all layers referenced by that image.
- **Unique size:** data used exclusively by that image and not shared with others.
- **Shared size:** data referenced jointly by multiple images.
- **Physical disk usage:** actual blocks allocated after accounting for snapshotters, filesystems, caches, and metadata.

Different tools may use slightly different terminology. Read a tool's documentation before comparing metrics.

## 8. Reading Docker Commands to Measure the Right Quantities

### 8.1. Listing Images and Displayed Sizes

~~~bash
docker image ls
~~~

Docker's `SIZE` column shows the cumulative size of layers in an image as reported by Docker. This is the logical size of layers referenced by the image—not the exact bytes guaranteed to transfer on the next pull, nor an exact measure of unique blocks on the host.

When multiple images share layers, summing `SIZE` across rows double-counts shared data.

### 8.2. Viewing Shared Size and Unique Size

~~~bash
docker system df
docker system df -v
~~~

The first command gives an overview of disk usage across images, containers, volumes, and build cache. The verbose option shows per-image details, including shared and unique sizes as calculated by Docker. This is a helpful starting point to see which images hold large unique data and which share many layers.

Docker metrics reflect Docker's resource tracking. They do not necessarily match raw physical filesystem usage, especially with snapshotters, filesystem compression, or alternative storage backends.

### 8.3. Viewing Container Sizes

~~~bash
docker ps --size
~~~

The `SIZE` column displays the container's writable layer size; virtual size may include read-only image data plus the writable layer. Containers from the same image can share image layers while having different writable layer sizes.

Do not confuse writable layer size with volume size. Data written to volumes or bind mounts is generally excluded from the container's writable layer metrics.

### 8.4. Inspecting Metadata and Layer DiffIDs

~~~bash
docker image inspect orders-api:1.0
~~~

Inspect output provides `RootFS` details and the list of layer DiffIDs. These DiffIDs represent digests of uncompressed filesystem layers. To check compressed blob descriptors and sizes in the manifest, inspect the manifest on the registry using an appropriate tool, such as:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.0
~~~

This displays registry image details and platform manifests. To inspect raw descriptor `size` fields, use dedicated OCI/registry tools or query manifests via the Distribution API. Make sure you inspect the right platform manifest when comparing numbers.

## 9. Estimating Disk Capacity and Bandwidth for Deployments

### 9.1. Estimating Pull Bandwidth

To estimate pull traffic, identify which manifest a node will select and sum the sizes of blobs not yet on that node. Exclude layers already in the content store. For a clean node, the manifest's total compressed blob size gives an initial estimate.

Ideal download time can be approximated as:

\[
T \approx \frac{S_{\text{transfer}}}{B_{\text{effective}}}
\]

Where:

- \(S_{\text{transfer}}\) is total bytes to transfer for missing blobs.
- \(B_{\text{effective}}\) is effective network throughput available to the node for pulling.

Real-world duration is also affected by registry latency, request counts, bandwidth limits, concurrent load, retries, decompression, and disk writes. When many fresh nodes pull a large image concurrently, consider node-level caching, registry mirrors, or platform image distribution mechanisms.

### 9.2. Estimating Disk Capacity

Host disk provisioning must not rely solely on downloaded blob sizes. Budget capacity by category:

| Capacity category | Estimation approach |
|---|---|
| Image blobs | Total compressed blobs retained in content store, excluding shared portions |
| Image snapshots/filesystem | Unpacked layer data or snapshots required by the runtime |
| Writable layers | Maximum or expected write volume over container lifecycles |
| Volumes and bind mounts | Application data needing persistence, growth, and local backups if any |
| Logs and temp data | Retention policies, generation rates, and log size limits |
| Build cache | Build frequency, cache retention, and permitted cache size |
| Metadata and headroom | Runtime/filesystem metadata, image updates, and operational free space |

Never provision disk space equal merely to displayed image sizes. Leave headroom for pulling new images during rollouts, retaining older versions for rollbacks, and growth in volumes and logs.

### 9.3. Fresh Pulls and Version Updates

During rollouts, a node may retain an old image while pulling a new one. If base layers are shared, incremental storage growth can be smaller than the full size of the new image. If the base image changed significantly, newly stored layers can grow considerably.

After deployment, removing a tag or container does not necessarily delete every blob immediately. A blob may still be referenced by another image or kept by caches, snapshots, or garbage collection policies. Runtimes typically reclaim unreferenced content only when appropriate cleanup procedures run.

## 10. Factors That Cause Measurements to Differ

When two tools report different sizes, check these factors:

1. **Compression:** one tool reports compressed blobs while another reports uncompressed layers.
2. **Platform manifest:** each architecture can use different layers.
3. **Shared layers:** one tool sums per image while another separates unique/shared usage.
4. **Snapshotter:** data may be stored as blobs, unpacked directories, copy-on-write snapshots, or lazy-pull blocks.
5. **Writable layer:** runtime writes can expand container footprint even when the image is unchanged.
6. **Volumes and bind mounts:** application data sits outside images yet consumes host disk.
7. **Build cache:** layers or artifacts not attached to current images may still consume disk.
8. **Filesystem:** metadata, block allocation, sparse files, compression, and deduplication affect actual block counts.
9. **Garbage collection:** unreferenced blobs may not be reclaimed immediately.
10. **Measurement tool:** some tools report apparent size, some allocated size, and others runtime-managed capacity.

For example, a registry reporting 65 MB while `docker image ls` reports 170 MB is not necessarily a bug. One may report compressed blobs while the other reports unpacked logical layers. If the host retains both a blob content store and unpacked snapshots, disk usage can even exceed the sum of those two figures.

## 11. Hands-On Lab: Measuring an Image from Registry to Host

The following lab compares metrics before and after pulling an image. You need Docker Engine, registry access, and an image you are permitted to pull. Replace the image reference with an appropriate repository and tag.

### Step 1: Check State Before Pulling

~~~bash
docker image ls
docker system df -v
~~~

Record existing images, shared size, unique size, and total Docker disk usage. If the image already exists locally, pick an uncached image/tag or use a clean test node to observe initial download volume.

### Step 2: Pull the Image

~~~bash
docker pull registry.example.com/team/orders-api:1.0
~~~

Note which layers are downloaded versus reported as already existing. Existing layers normally do not need re-transferring. Pull output helps observe per-layer metrics, though it is not an exact physical block measurement.

### Step 3: Inspect the Image and Metadata

~~~bash
docker image ls registry.example.com/team/orders-api
docker image inspect registry.example.com/team/orders-api:1.0
docker system df -v
~~~

Compare image `SIZE`, `RootFS` DiffIDs, and shared/unique figures reported by Docker. To compare against the registry, check the manifest and descriptor sizes for the exact platform.

### Step 4: Run a Container and Generate Test Writes

~~~bash
docker run -d --name image-size-lab registry.example.com/team/orders-api:1.0
docker ps --size
docker stats image-size-lab
~~~

If the image lacks a suitable default process or exits immediately, use a test image with a long-running process and file-writing tools. Watch the writable layer grow as the application writes to the container filesystem. Do not attach a volume if your goal is measuring the writable layer; then perform a separate run with a volume to distinguish capacity between the two locations.

### Step 5: Clean Up

~~~bash
docker stop image-size-lab
docker rm image-size-lab
~~~

Only remove test images or caches once you confirm no other workloads rely on them. Removing a container does not automatically delete shared image blobs.

## 12. Best Practices for Optimizing Size and Capacity

Several build and operational choices reduce transferred and stored data:

- **Use multi-stage builds:** keep compilers and build tools in separate stages, copying only necessary runtime artifacts to the final stage.
- **Choose suitable base images:** avoid shipping unneeded packages, shells, or tools in production images; weigh patching and debugging needs.
- **Optimize layer order:** place infrequently changing steps first to maximize cache reuse; combine package installs and cache cleanup in the same step where appropriate.
- **Never write secrets into layers:** deleting a secret in a later layer does not erase content stored in earlier layers. Use secret mounts or build/runtime secret mechanisms.
- **Shrink the build context:** use `.dockerignore` to exclude unnecessary build directories, repository metadata, logs, and local files.
- **Use digests and manage versions:** deploy exact tested image contents, keeping provenance and layer reuse clear.
- **Maintain sensible registry caching:** use registry mirrors or caching policies when many nodes frequently pull common images.
- **Manage logs, volumes, and writable layers:** set retention, quotas, and cleanup jobs; avoid writing persistent data into writable layers.
- **Monitor garbage collection:** reclaim unreferenced images and blobs via runtime tools instead of manually deleting runtime-managed data.
- **Measure on real hosts:** compare pull times, decompression CPU, filesystem usage, and writable/volume growth rather than optimizing a single number.

Smaller images generally transfer faster and reduce storage costs, yet you should not strip out tools or libraries needed for security, certificates, operability, and patching. The goal is removing excess content while preserving application execution and maintainability.

## 13. Conclusion

Image size transferred over a registry typically reflects compressed layer blobs. Unpacked filesystem size is larger or differs depending on content and compression algorithms. Disk usage on a host also depends on the content store, snapshotter, shared layers, writable layers, volumes, logs, caches, metadata, and filesystem block allocation.

When evaluating an image, specify clearly whether you are measuring compressed blobs, uncompressed layer content, unique image usage, shared layers, or actual allocated disk blocks. Use manifests to understand blob sizes, runtime tools to inspect shared/unique and writable layer usage, and filesystem tools to measure physical usage. Distinguishing these quantities helps forecast pull bandwidth, size nodes properly, manage rollouts, and avoid deleting data still needed by active workloads.
