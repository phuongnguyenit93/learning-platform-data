# Layer Sharing Mechanism and Storage Size Calculation

When running `docker image ls`, you might see three images each reporting around 300 MB, and conclude they occupy 900 MB of disk space. That conclusion is usually **incorrect**: multiple images and containers can share immutable **image layers**. Docker only needs to store one appropriate copy of shared content, while each container has its own writable layer. Therefore, you must distinguish **logical image size**, **shared data**, **unique data**, and **actual storage space on disk**.

This lesson belongs to the **Images and Layers** chapter of the Docker module, within the scope of Docker Engine architecture, Dockerfiles, BuildKit, containers, networking, volumes, and Compose deployments. After this lesson, you will be able to explain why pulling another image does not always consume its full displayed size, why editing a small file inside a container can significantly grow its writable layer, how to read `docker system df` metrics, and how to optimize builds and clean up data safely in operations.

## 1. Foundational Concepts

A **Docker image** is a collection of layered immutable filesystem content, plus configuration and metadata for creating containers. A **layer** is a filesystem change (adding/modifying/deleting files) represented and referenced in the image's layer chain. An image typically has multiple layers inherited from a base image and build steps, though **not every Dockerfile instruction creates a data-bearing filesystem layer**.

When creating a container from an image, Docker provides a unified filesystem view composed of **read-only** image layers and a container-specific **writable layer**. Runtime changes do not modify the image's underlying layers.

| Concept | Meaning | Storage Characteristics |
|---|---|---|
| **Image ID** | Content-based identifier of the image config | Two tags can point to the same image ID |
| **Repository:tag** | Reference name such as `web:1.2` or `web:latest` | Can move to another image ID; tags do not prove two images have different data |
| **Filesystem layer** | Change content at one step in the filesystem chain | Can be shared when referencing the same content/layer chain |
| **Read-only image layers** | Layers forming the container's base filesystem | Multiple containers can share them; cannot be modified by a container |
| **Writable container layer** | Changes belonging solely to a specific container | Grows when creating/modifying/deleting data per overlay storage behavior |
| **Named volume / bind mount** | Data attached to a container from separate storage | Not simply counted as the writable layer; has its own lifecycle/storage rules |
| **Build cache** | Intermediate results and data helping the builder reuse builds | Can consume disk even when no application image needs to run |

### 1.1. A Tag Is Not a Filesystem Copy

Suppose:

~~~bash
docker pull alpine:3.21
docker tag alpine:3.21 alpine:for-lab
docker image ls alpine
~~~

`alpine:3.21` and `alpine:for-lab` here point to **the same image ID**. Adding a new tag does not duplicate all layers. Two different image names are insufficient to conclude there are two datasets on disk.

Conversely, two different image IDs **can** share most of their base layers. For example, two Java applications sharing a standard JRE image can share the base layers within the same Docker Engine; only application layers and differing layers require additional storage.

### 1.2. How Are Layers Identified?

Docker and modern image formats use **content-addressable identification**. Several related digests exist and must not be treated as completely interchangeable:

- **Image ID** is typically the digest of the **image config** content, not the tag string.
- **DiffID** is the digest of the **uncompressed** layer content, appearing under `RootFS.Layers` in `docker image inspect` output.
- **Registry blob digest** identifies the blob transferred/stored in the distribution format (typically compressed layer data). The same filesystem layer can have a different transferred byte count than its uncompressed byte count.
- **ChainID** is an identifier combining the relationship of layers in a chain; an identical content change placed atop a different parent may not have the same chain identifier.
- **Manifest digest** identifies an image manifest in a registry; for multi-architecture images there can also be an **image index/manifest list** and separate digests per platform.

Do not take an arbitrary `sha256:...` string and treat it simultaneously as an image ID, DiffID, and manifest digest. When diagnosing, explicitly state **which object the digest belongs to**.

## 2. Why Can Docker Share Layers?

An image is assembled from a chain of filesystem layers. If two images reference the same base layers, Docker Engine or the underlying containerd image storage system can **reuse existing content**.

~~~mermaid
flowchart TB
    L1["Layer A<br/>Linux base: 55 MiB"] --> L2["Layer B<br/>Shared runtime: 25 MiB"]
    L2 --> LA["Layer C<br/>App A: 12 MiB"]
    L2 --> LB["Layer D<br/>App B: 15 MiB"]
    LA --> IA["Image app-a<br/>92 MiB logical"]
    LB --> IB["Image app-b<br/>95 MiB logical"]
    IA --> CA["Container A<br/>writable: 2 MiB"]
    IB --> CB["Container B<br/>writable: 5 MiB"]
    V["Named volume<br/>separate data"] --- CA
~~~

Assume the numbers in the diagram are **rounded uncompressed sizes** and they share exactly layers A + B:

- Image A has logical size: 55 + 25 + 12 = **92 MiB**.
- Image B has logical size: 55 + 25 + 15 = **95 MiB**.
- Summing both image sizes: 92 + 95 = **187 MiB**. This sum **double-counts** 80 MiB of shared layers.
- Total **hypothetical deduplicated** image content: 55 + 25 + 12 + 15 = **107 MiB**.
- Two hypothetical writable layers add 2 + 5 = **7 MiB**.
- Total image + writable layers in this simplified model: 107 + 7 = **114 MiB**.

The figure **114 MiB is not an actual disk measurement**: it excludes filesystem metadata, compressed layer/image storage, logs, volumes, build cache, runtime overhead, block allocation, copies/snapshot mechanics, and measurement tool limitations. If data is heavily compressed or the backend stores data differently, actual filesystem bytes used can differ substantially.

### 2.1. Where Does Layer Sharing Save Resources?

When pulling image B after image A, Docker may already hold blobs corresponding to layers A and B. Those blobs may **not need to be downloaded and stored again** as they were the first time. Only layer D and appropriate metadata are needed. Consequently, pull output often shows several layers already existing or reused.

When running multiple containers **from the same image**, the containers do not need to copy all image layers. Each container receives its own writable layer. If no files are modified, the writable layer size can remain tiny even if `docker image ls` reports a large image.

### 2.2. Conditions for Layer Reuse

Do not assume "conceptually the same base image" always shares every blob. Reuse depends on **actual byte content and layer chains**:

- Two Dockerfiles using the same base image **pinned to the same digest and platform**, with compatible layer histories, easily share the base portion.
- Two builds can reuse cache when instructions, inputs, and cache conditions match; modifying a file `COPY`-ed before dependency installation can force subsequent steps to rebuild.
- Two images with the same tag pulled at different times can reference different digests because tags can change.
- `linux/amd64` and `linux/arm64` images of the same multi-arch tag can contain different layers.
- If byte data differs, identical filenames or package versions alone do not prove blobs are identical.

**Benefits of layer sharing** include reduced storage footprint, reduced network transfer, and improved cache reuse; exact savings depend on content, image store, operating system, and storage driver.

## 3. Union Filesystems and Copy-on-Write Mechanics

To give a container a complete filesystem view, the storage driver/snapshotter combines the **read-only** image layers with a **writable** layer. On Linux, **OverlayFS/overlay2** is common in many Docker environments, though Docker versions and configurations can use other snapshotters or backends. Never treat `overlay2`'s internal path details as a universal API across all Docker Engines.

~~~mermaid
flowchart TB
    U["Upperdir<br/>writable layer of container C1"] --> M["Merged filesystem<br/>seen by container C1"]
    L3["Lower layer 3<br/>application"] --> M
    L2["Lower layer 2<br/>runtime"] --> M
    L1["Lower layer 1<br/>base"] --> M
    U2["Separate upperdir<br/>container C2"] --> M2["Merged filesystem<br/>container C2"]
    L3 --> M2
    L2 --> M2
    L1 --> M2
~~~

A process inside the container sees **one directory tree**. Underneath, however, data is looked up in the topmost layer first, then down through lower layers.

### 3.1. Reading Files Does Not Duplicate Layers

If containers A and B both read `/usr/lib/libexample.so` from a shared image layer, the file does not need to be copied into each container's writable layer merely for reading. The kernel and page cache can help share read-only pages in memory, though RAM usage does not equate directly to disk image size numbers.

### 3.2. Modifying Read-Only Files Can Trigger Copy-Up

Suppose an image contains an 80 MiB file `/opt/data.bin`. Container C1 modifies **one byte** in that file. Under OverlayFS's typical copy-on-write behavior, the first write may need to **copy-up the entire file** from the lower layer to the upper layer to perform the edit.

When that happens:

- The image layer containing the old file **still exists** and can remain shared by other containers.
- Container C1 gets the modified copy in its **own writable layer**.
- Container C2, having not modified the file, still reads the original content from the image.
- C1's writable layer can grow by nearly the entire file's size, rather than just one byte; actual results depend on backend, filesystem features, and measurement method.

This is why **you should not continuously write changing data to large files baked into the image**. For persistent or write-heavy data, volumes or dedicated storage services are usually more suitable.

### 3.3. Deleting Files Does Not Necessarily Free Image Space

When a container "deletes" a file residing in a lower layer, the overlay can create a **whiteout** to hide the file from the merged view. The file in the underlying layer **still exists** for other containers and dependent images to use.

The same applies in a Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/big.bin bs=1M count=8
RUN rm /big.bin
~~~

In the final image's filesystem, `/big.bin` does not appear, yet the content created in the earlier layer **is not removed from layer history** simply by a `RUN rm` instruction in a later layer. Hence, deleting a large file in a **separate `RUN` command** generally does not shrink the image as expected.

If a file is only temporary build data, creating and deleting it **within the same `RUN` instruction** avoids keeping that content in the resulting layer:

~~~dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/tmp/big.bin bs=1M count=8 \
    && test -f /tmp/big.bin \
    && rm /tmp/big.bin
~~~

This example only illustrates the layer model; in real builds, avoid creating redundant data in the first place and use **multi-stage builds** to copy only the runtime artifact into the final stage.

## 4. Reading Size Numbers: Know What Is Being Measured

Docker has several commands that report "size." They do not necessarily measure the same thing.

| Command / Column | What Does It Represent? | What Must Not Be Inferred? |
|---|---|---|
| `docker image ls`, **SIZE** column | Logical/cumulative size of the image, typically uncompressed filesystem content | Not incremental space added if the image already shares layers |
| `docker image history IMAGE`, **SIZE** column | Size associated with steps in build history | Not every line equals one data layer; metadata instructions produce empty history entries |
| `docker system df` | Overview of images, containers, local volumes, and build cache reported by Docker | Does not cover every data type or every host disk consumer |
| `docker system df -v` | Expanded image details such as **SHARED SIZE**, **UNIQUE SIZE**, container usage count | Do not arbitrarily sum columns to predict bytes freed on deletion |
| `docker container ls -s` or `docker ps -s` | Writable layer **SIZE** and **virtual size** including image content | Virtual size is not new disk space created for that container |
| `docker volume ls` | List of volumes | Does not directly report full filesystem size of each volume |
| `docker buildx du` | Cache usage of the selected Buildx builder, if Buildx supports it | Not identical to total images and Engine volumes |
| `df -h` on a Linux host | Capacity and usage of mounted filesystems | Cannot automatically separate bytes per individual image/container/volume |

### 4.1. Logical / Virtual Image Size

If two images share a 100 MiB base layer and each adds 10 MiB of its own, `docker image ls` may report **110 MiB for each image**. Summing gives 220 MiB, while **distinct image content** is only about 120 MiB under the simplified assumption.

The `docker image ls` figure is useful for knowing **the filesystem footprint an image requires**, comparing builds, and tracking image size growth trends. It does not fully answer "how many bytes will pulling this image add on the current host?"

### 4.2. Shared Size, Unique Size, and Reclaimable

`docker system df -v` gives more detail on layer sharing. Conceptually:

- **SHARED SIZE:** the portion of the image size shareable with other images as reported by Docker.
- **UNIQUE SIZE:** the unshared size attributed solely to that image in the measurement.
- **RECLAIMABLE:** the amount Docker considers **potentially reclaimable** given usage and resource state at measurement time.

There are two key caveats. First, **shared size shown across multiple images can be double-counted if you sum rows yourself**. Second, an image with no running containers does not automatically mean untagging it frees the entire `SIZE`: layers may still be referenced by other images, stopped containers, or caches.

Thus, **reclaimable is an indicator to guide cleanup decisions, not a guarantee of exact bytes the OS will return**.

### 4.3. Container Writable Size and Virtual Size

When running:

~~~bash
docker container ls -s
~~~

Docker typically shows the `SIZE` column in the form:

~~~text
4.2MB (virtual 106MB)
~~~

Numbers in parentheses are illustrative formatting, not required output. Here:

- `4.2MB`: estimated size of the container's **writable layer**.
- `106MB virtual`: writable layer plus the size of the image the container uses.
- If 10 containers share a 100 MB image, do not add 10 times 100 MB as **new physical disk usage** on the host.

**Do not use writable size to estimate all container data.** Data in named volumes, bind mounts, driver-managed logs, certain metadata files, and actual filesystem block allocation may sit outside this metric or be accounted for differently.

### 4.4. Download Size from Registry Differs from Unpacked Size

Registries normally distribute **layer blobs that may be compressed**. Network transfer and compressed blob storage do not equal the size of unpacked filesystem data or runtime snapshots. For example, a 100 MiB file full of zeros compresses heavily, whereas already-compressed data barely shrinks.

Thus, three values can differ sharply for the same image:

1. **Compressed size** on the registry or network transfer volume.
2. **Uncompressed / virtual image size** as displayed by Docker.
3. **Actual allocated space** in the Engine's image store/snapshotter/filesystem.

Differences also depend on the image store, filesystem, deduplication, metadata, filesystem block allocation, and retained build cache.

## 5. Calculating Storage Size with Shared Layers

For storage budgeting, you can use a **set union of distinct layers** model. Let $I_1,\ldots,I_n$ be images. Each image references a set of layers; let $L$ be the **union** of layers that actually need to be stored, and $s(l)$ be the size of layer $l$ using **the same measurement unit**.

Ignoring overhead, compression, and implementation differences:

$$
S_{\text{images, unique}} \approx \sum_{l\in L} s(l)
$$

If there are containers $C_1,\ldots,C_m$ with corresponding writable layers $w_j$, then:

$$
S_{\text{images+containers}} \approx \sum_{l\in L}s(l) + \sum_{j=1}^{m}w_j
$$

To estimate total Docker storage on the host, add **volumes**, **logs**, **build cache**, metadata, and other parts, while avoiding double-counting data shared across resource sets:

$$
S_{\text{Docker, estimate}} \approx
S_{\text{layers stored}}+
S_{\text{writable}}+
S_{\text{volumes}}+
S_{\text{logs}}+
S_{\text{build cache not already counted}}+
S_{\text{overhead}}
$$

This formula is a **mental model**, not an exact formula for every Docker storage backend. Some caches/snapshots can reference the same content; compression or copy-on-write can make actual physical bytes differ from the sum.

### 5.1. Example with Three Images and Four Containers

Assume the layers of three images have this structure:

| Component | Assumed Size | Used By? |
|---|---:|---|
| Shared base layer A | 60 MiB | All three images |
| Shared runtime layer B | 40 MiB | Web and Worker images |
| Web layer | 10 MiB | Web image |
| Worker layer | 25 MiB | Worker image |
| Tool layer | 5 MiB | Tool image |

Logical sizes:

- Web = 60 + 40 + 10 = **110 MiB**.
- Worker = 60 + 40 + 25 = **125 MiB**.
- Tool = 60 + 5 = **65 MiB**.
- Summing three `docker image ls` rows = **300 MiB**.

However, the union of distinct layers is only **60 + 40 + 10 + 25 + 5 = 140 MiB** under these assumptions. If you run two Web containers, one Worker, and one Tool, with writable layers of 3, 4, 8, and 1 MiB respectively, the writable part adds **16 MiB**. Total image + writable layers in the model is roughly **156 MiB**, before counting other components.

If you stop and remove **one** Web container, only that container's writable portion can potentially be reclaimed; Web's image layers are still needed by the remaining Web container. If you delete the Tool image tag, the 60 MiB base layer is still used by Web/Worker; you cannot count 65 MiB as guaranteed freed bytes.

### 5.2. The "Pull Another Image" and "Remove an Image" Questions

Ask: **which layers are already on the machine?** and **what still references them afterward?**

- Pulling a new image: incremental cost is close to **blobs/layers not yet present**, plus needed metadata/snapshot data; not the full logical size of the image.
- Removing an image/tag: disk usage may drop very little if the image has other tags, or if layers are still referenced by other images/containers/caches.
- Removing a container: usually removes the container's writable layer; named volume data **is not automatically removed** without an explicit volume-removal action.
- Pruning build cache: can free old build results, though the next build may have to recompute/re-download.

Never build disk cleanup policies around summing `SIZE` columns blindly while ignoring reference relationships.

## 6. Hands-On A — Two Images Sharing Base Layers

Objective: create two images sharing a custom-built base image, observe the shared portion via `RootFS.Layers` and `docker system df -v`, then create containers to inspect writable layers. Example commands are written for Linux/macOS/WSL shells; basic `docker ...` lines also work in PowerShell. Just create the specified Dockerfiles using an editor.

**Prerequisites:** Docker Engine running in Linux containers mode; names `layer-lab-...` not already used by another project. If identically named resources already exist, rename the lab resources before running to avoid affecting old data.

### 6.1. Create the Base Image Dockerfile

In a new directory named `layer-lab`, create `Dockerfile.base`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /opt/lab \
    && dd if=/dev/zero of=/opt/lab/shared.bin bs=1M count=4
~~~

The `dd` line creates a 4 MiB file inside the base layer to provide easily observable shared content. Because an all-zero file compresses well, **actual storage usage will not necessarily rise by 4 MiB**.

Build the base:

~~~bash
docker build -f Dockerfile.base -t layer-lab-base:1 .
docker image inspect layer-lab-base:1 --format 'id={{.Id}}'
docker image history layer-lab-base:1
~~~

### 6.2. Create Two Dockerfiles Using the Same Base

Create `Dockerfile.a`:

~~~dockerfile
FROM layer-lab-base:1
RUN printf 'alpha\n' > /opt/lab/variant.txt
CMD ["sh", "-c", "cat /opt/lab/variant.txt; exec sleep 3600"]
~~~

Create `Dockerfile.b`:

~~~dockerfile
FROM layer-lab-base:1
RUN printf 'beta\n' > /opt/lab/variant.txt
CMD ["sh", "-c", "cat /opt/lab/variant.txt; exec sleep 3600"]
~~~

Build both images:

~~~bash
docker build -f Dockerfile.a -t layer-lab-a:1 .
docker build -f Dockerfile.b -t layer-lab-b:1 .
docker image ls layer-lab-base
docker image ls layer-lab-a
docker image ls layer-lab-b
~~~

The displayed logical sizes of images A and B may both include most of the base size. Summing both image sizes will **count the base at least twice**.

### 6.3. Compare Layers and Shared Portion

~~~bash
docker image inspect layer-lab-base:1 --format '{{json .RootFS.Layers}}'
docker image inspect layer-lab-a:1 --format '{{json .RootFS.Layers}}'
docker image inspect layer-lab-b:1 --format '{{json .RootFS.Layers}}'
docker system df -v
~~~

Observe:

1. The DiffID lists (`RootFS.Layers`) of images A and B share a **common prefix** corresponding to the base's layers.
2. Images A and B have different layers for the `RUN printf ...` instruction because the content of `variant.txt` differs.
3. The `CMD` line can alter image metadata without adding a data-bearing filesystem layer.
4. In `docker system df -v`, Docker may report **shared** and **unique** portions of images; do not directly sum `SHARED SIZE` across two rows to calculate physical disk usage.

If Docker is using the containerd image store or another snapshotter, numbers/columns may not match the exact sum of DiffID sizes; compare based on **shared vs. distinct layer relationships**, rather than expecting exact byte matches per item.

### 6.4. Create Two Containers from the Two Images

~~~bash
docker run -d --name layer-lab-a-run layer-lab-a:1
docker run -d --name layer-lab-b-run layer-lab-b:1
docker logs layer-lab-a-run
docker logs layer-lab-b-run
docker container ls -s --filter name=layer-lab-
~~~

Expected log outputs are `alpha` and `beta` respectively. Both containers share the base layers while having **separate** container IDs and writable layers.

Write a new file only in container A:

~~~bash
docker exec layer-lab-a-run sh -c 'echo changed-by-a > /tmp/new-file.txt'
docker exec layer-lab-a-run cat /tmp/new-file.txt
docker exec layer-lab-b-run sh -c 'test -f /tmp/new-file.txt && cat /tmp/new-file.txt || echo not-found'
docker container ls -s --filter name=layer-lab-
~~~

Expected output in container B is `not-found`. Reason: the file was created in A's writable layer; shared image layers were not modified.

### 6.5. Test Copy-on-Write When Modifying a Base File

In container A, modify `shared.bin` which resides in a lower layer:

~~~bash
docker exec layer-lab-a-run sh -c 'printf x >> /opt/lab/shared.bin'
docker container ls -s --filter name=layer-lab-
~~~

With common OverlayFS, this operation **can trigger a copy-up** of the 4 MiB file into container A's writable layer. Consequently, A's writable layer size can grow far more than the single byte `x` appended. Results depend on backend, byte-counting method, measurement timing, and host filesystem; treat this as a **qualitative observation**, not a fixed byte expectation.

Check from container B:

~~~bash
docker exec layer-lab-a-run wc -c /opt/lab/shared.bin
docker exec layer-lab-b-run wc -c /opt/lab/shared.bin
~~~

A is expected to see **4,194,305 bytes**, while B sees **4,194,304 bytes**. Each container sees its own state; the original lower layer is not modified by A.

### 6.6. Clean Up Only Resources Created by the Lab

~~~bash
docker rm -f layer-lab-a-run layer-lab-b-run
docker image rm layer-lab-a:1 layer-lab-b:1 layer-lab-base:1
docker system df
~~~

This cleans up **the lab objects**. If other images still reference base layers or build cache holds content, bytes returned to the filesystem may be smaller than the `SIZE` values seen earlier. Never run `docker system prune -a --volumes` to "clean everything" because it can delete data for unrelated projects.

## 7. Hands-On B — Named Volume Independent of the Writable Layer

Create a volume and write data from a short-lived container:

~~~bash
docker volume create layer-lab-data
docker run --rm -v layer-lab-data:/data alpine:3.21 sh -c 'echo persisted > /data/demo.txt'
~~~

Create a **new** container and read it back:

~~~bash
docker run --rm -v layer-lab-data:/data alpine:3.21 cat /data/demo.txt
~~~

Expected output:

~~~text
persisted
~~~

Here:

- Both containers were removed after running because `--rm` was used.
- Named volume `layer-lab-data` is managed independently and retains the file.
- Volume data **is not a new layer in the Alpine image**.
- A container's writable size measurement does not represent total volume bytes.

To inspect where Docker Engine manages the volume:

~~~bash
docker volume inspect layer-lab-data
docker volume ls
~~~

The `Mountpoint` field in `docker volume inspect` is a location managed by the **Engine host**, which may reside inside a VM/WSL when using Docker Desktop; do not directly modify files in that internal directory by bypassing Docker.

Once certain the lab data is no longer needed:

~~~bash
docker volume rm layer-lab-data
~~~

Production data requires separate backups, recovery policies, and access controls; volumes help data survive container replacement, **not act as backups**.

## 8. Build Cache Also Consumes Disk and Is Not a Running Image

BuildKit can keep cache to reuse build steps, reducing time and data processing during rebuilds. Cache can include intermediate layers, snapshot data, or cache mounts. It remains helpful even when the final image does not contain all intermediate data.

Inspect Docker/Buildx cache information:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` may require a supported Buildx version and reflects only **the currently selected builder**. If a machine has multiple builders, each builder's cache can differ. Build cache does not necessarily appear identically in image lists, and cache numbers may share snapshots/blobs with other components.

### 8.1. Why Does Dockerfile Ordering Affect Cache?

Suppose a Python application defines libraries in `requirements.txt`.

Suboptimal Dockerfile:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
CMD ["python", "app.py"]
~~~

If only `app.py` is edited, the `COPY . .` step changes, which can prevent the subsequent library installation step from reusing cache.

More cache-friendly Dockerfile:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
~~~

Now changing `app.py` does not force changing the input to the dependency installation layer, so BuildKit **can** reuse the cached library install if other conditions remain compatible.

A `.dockerignore` file should exclude items that do not belong in the build context, for example:

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
node_modules/
logs/
~~~

`.dockerignore` reduces context size, prevents redundant or sensitive files from entering the build, and lowers the risk of cache invalidation caused by unrelated files. However, **do not treat `.dockerignore` as your sole secret protection mechanism**; manage secrets properly, such as with BuildKit secret mounts.

### 8.2. Do Not Leave Sensitive or Large Files in Old Layers

If one Dockerfile step `COPY`s a file containing passwords and a later step runs `RUN rm`, the sensitive content can **still remain in historical layers** even though it does not appear in the final filesystem. The same happens with large temporary files and package caches removed in later layers.

To reduce risk and size:

1. Use **multi-stage builds** for compiled applications: the build stage holds compilers, build dependencies, and temporary files; the final stage holds only the runtime artifact.
2. Combine **creating and cleaning temporary files** within the same appropriate step.
3. Do not copy the entire repository only to delete secrets/extra files later; filter beforehand with `.dockerignore` and selective `COPY`.
4. Use appropriate BuildKit secret mounts/SSH mounts to provide temporary data during build without putting it into image layers.
5. Intentionally pin base images and dependencies, verify SBOMs/vulnerabilities, and rebuild when patches arrive.

Layer sharing saves storage, yet also ties into **supply-chain security**: the final image can retain contents from an earlier layer, even if users cannot see that file in the merged filesystem.

## 9. When to Remove Images, Containers, Volumes, or Build Cache?

Commands with similar names have very different scopes:

| Operation | Affected Objects | Considerations |
|---|---|---|
| `docker rm <container>` | Stopped container, along with its writable layer | Does not remove images; named volumes normally remain |
| `docker image rm <image>` | Tag/image and unreferenced layers when cleanable | If other images/containers/caches still reference layers, full size is not freed |
| `docker builder prune` | Builder cache within command scope | Can make subsequent builds slower |
| `docker buildx prune` | Buildx cache of the selected builder | Has filtering/limit flags to understand before running |
| `docker image prune` | Unused images matching prune criteria | Scope can be broader than one specific image you picked |
| `docker container prune` | Stopped containers | Can delete writable layers containing unexported data |
| `docker volume prune` | Volumes Docker deems unused per command criteria | **Risks deleting persistent data** if used carelessly |
| `docker system prune` | Groups of unused resources per Docker criteria | Read scope and impact of every flag before running |

In labs, prefer **removing newly created resources by name** after checking. Never run `prune` on a shared machine just to "see if disk space drops."

**Why hasn't the Docker Desktop virtual disk file shrunk after pruning?** Docker Desktop/WSL 2/VMs can use dynamically expanding virtual disks. Deleting data **inside** the VM filesystem frees logical space for the Engine, yet the host-side VHDX/virtual disk file does not immediately shrink proportionally. Check the disk reclamation procedure supported by your Docker Desktop/WSL version, and ensure backups exist before manipulating storage files.

## 10. Resolving Common Misconceptions

| Observation / Claim | Correct Explanation | How to Check |
|---|---|---|
| "Two images of 500 MB and 600 MB definitely take 1.1 GB" | They may share many base layers; logical sum double-counts | `docker system df -v`, compare `RootFS.Layers` |
| "Adding a tag duplicates the image" | A new tag can point to the same image ID | `docker image ls`, `docker image inspect` |
| "Running 10 more containers copies the image 10 times" | Read-only layers are shared; each container has its own writable layer | `docker container ls -s` |
| "Modifying 1 byte grows the writable layer by exactly 1 byte" | Overlay copy-up may copy the entire file from the lower layer | Compare writable size and file state in lab |
| "Deleting a large file in the last Dockerfile layer shrank the image" | File can still remain in earlier layers; new layer creates a whiteout | `docker image history`, rebuild after fixing Dockerfile |
| "`docker logs` live in the writable layer, so `docker ps -s` measures all disk" | Docker logging drivers usually store/count logs separately, not simply in the writable layer | `docker inspect` log config, check host disk |
| "Volumes are counted in image size" | Volumes have separate lifecycles and metrics | `docker volume inspect`, `docker system df -v` |
| "Building and removing the tag reclaims all disk space" | Cache and other images may still reference the content | `docker system df -v`, `docker buildx du` |
| "Windows virtual disk file stays large, so Docker deleted nothing" | VM disk file may not be compacted even after internal data was cleaned | Compare Docker stats, VM filesystem, and host disk |
| "Image is 70 MB compressed on registry, so Docker host needs only 70 MB" | Compressed blobs, unpacked data, and runtime snapshots are different measurements | Check image size, storage backend, and real disk usage |
| "Two images with the same tag name have the same layers" | Tags can update over time/platform | Record exact digests/IDs and compare layers |
| "`docker system df` RECLAIMABLE equals guaranteed freed bytes" | Actual reclamation depends on shared references, cache, metadata, and storage mechanics | Clean up within controlled scope and re-measure |

Ordered diagnostic workflow:

1. Identify the **Docker Engine/context** in use to avoid looking at the wrong machine.
2. Check **image IDs and layer lists** of the relevant images.
3. Read **`docker system df -v`** to determine shared/unique portions and build cache.
4. Read **`docker container ls -s`** to inspect writable layers, then check logs/volumes separately.
5. Determine **which data can be removed** after verifying references and backups.
6. Clean **only the intended objects**, then re-measure from both Docker and the host/VM filesystem to understand what was reclaimed.

## 11. Integrated Practice and Self-Assessment Questions

**Scenario:** a system has three Compose services: `api` and `worker` inherit from the same runtime image, while `db` uses a database image. The operations team notices the sum of image `SIZE` values exceeds the estimated image storage reported by `docker system df`. Meanwhile, `api`'s writable layer grows every time a cache file is updated.

Learner tasks:

| Evidence | Required Explanation |
|---|---|
| List of image IDs, tags, and `RootFS.Layers` for `api`/`worker` | Which layers do the two images share? Why are tags insufficient to identify content? |
| `docker image ls` and `docker system df -v` | How does total virtual size differ from shared/unique storage? |
| Diagram of image and container layers | Which read-only layers are shared; which writable layers belong to each container? |
| Lab results from editing a file in a lower layer | How does copy-up grow the writable layer even when only a few bytes are changed? |
| List of project volumes/logs/caches | Which components are not counted inside image size or writable size? |
| Dockerfile reordering `COPY` and dependency installation | Why can BuildKit reuse cache and shorten build time? |
| Verified data cleanup procedure | Which objects are removed, which data must be backed up, and where to re-measure? |
| Image storage and security policy | How to keep sensitive data out of old layers, manage versions/digests, and scan for vulnerabilities? |

**Self-check questions:**

- **If two images of 92 MiB and 95 MiB share 80 MiB, roughly how much deduplicated image content is there?** About **107 MiB**, excluding overhead and backend storage details.
- **Why can `docker ps -s` report a large virtual size even when writable size is small?** Virtual size includes the logical size of the shared image; writable size is only what the container wrote itself.
- **Why does deleting a large file inside a container not delete the image layer containing that file?** Image layers are immutable; overlays typically use whiteouts or upper-layer overwrites.
- **When can writing a single byte add many megabytes?** When the backend must copy-up a large file from a lower layer into the writable layer.
- **Does removing an image tag always reclaim disk space equal to the SIZE column?** No, because layers may still be referenced by other images/containers/caches.
- **What mechanism keeps data across container recreation?** Volumes or external storage services alongside proper backups/recovery.
- **Why inspect build cache when a disk is full?** Cache can retain build results and snapshots even when the final application image does not use them.
- **Why is `RUN rm secret.txt` in a later layer insufficient to protect secrets?** Earlier layers can still retain the contents; prevent secrets from entering the image from the start and use proper build secret mechanisms.

Understanding layer sharing prevents double-counting image sizes, improves resource estimation, and anchors disk-full troubleshooting in evidence. More importantly, you know **which data is immutable and shared, which belongs solely to a container, which lives in volumes/logs/caches, and which actions can free it**. That is the foundation for optimizing Dockerfiles, using BuildKit, controlling resources, and protecting images when deploying multi-service Compose stacks.
