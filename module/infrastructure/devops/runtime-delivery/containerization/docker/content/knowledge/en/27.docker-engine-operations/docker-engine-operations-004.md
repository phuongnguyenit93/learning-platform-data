# Distinguishing Storage Driver, Image Store, and Volume Driver

A Docker host can hold dozens of images, many containers, and volumes containing critical data. When the disk fills up, an application loses data after recreation, or `docker image ls` suddenly appears empty after changing Engine configuration, the common question is: **What is Docker storing, where is it stored, and which component manages it?**

Three terms are easily used interchangeably:

- **Storage driver** (in classic Docker architecture): manages **image layers and the container's writable layer**; for example `overlay2`, `btrfs`, `zfs`, `vfs`.
- **Image store**: the backend holding **image objects/metadata and layer data** that Docker uses to pull, build, store, look up, and run images. Docker currently has the **classic image store** using graph/storage drivers and the **containerd image store** using a **content store + snapshotters**.
- **Volume driver**: manages **volumes for application data**, independent of the container's writable layer; the default is typically `local`, and volume plugins may also be used.

**A volume using the `local` driver does not mean Docker Engine uses a storage driver named `local`.** A machine using `overlay2` or containerd `overlayfs` for images can still use `local` for dozens of named volumes.

This lesson belongs to the **Docker Engine Operations** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, images/containers, Dockerfile/BuildKit, Compose, persistent storage, and security: understanding these three planes helps classify capacity incidents, preserve data across the right lifecycle, choose backends, and avoid dangerous data deletion or migration actions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Show that **image layers**, **container writable layers**, and **mounted volumes** belong to different lifecycles.
2. Distinguish classic storage drivers (`overlay2`, `vfs`, `btrfs`, `zfs`) from containerd snapshotters (`overlayfs` and other backends).
3. Explain why the **containerd image store** can store multi-platform image indices and build attestations, whereas the classic image store does not support those objects in the same way.
4. Read `docker info`, especially `Storage Driver` and `driver-type`, to identify the **actual backend** of a Docker daemon.
5. Read `docker volume inspect` to determine volume name, `Driver`, `Scope`, `Options`, and mountpoint if present.
6. Explain how `volume driver: local` differs from bind mounts, tmpfs, host filesystems, and remote/plugin volumes.
7. Build a lab proving that files in the **container layer disappear when the container is removed**, while data in a **named volume persists**.
8. Understand the effects of Docker Engine 29+, Docker Desktop, rootless mode, `data-root`, and switching image stores.
9. Analyze disk usage, backups, retention, plugin permissions, and risks when using `prune` or `down -v`.
10. Build a diagnostic checklist **without directly modifying** Docker's internal data directories.

**Primary scope:** Docker Engine running Linux containers. Windows-native containers, Docker Desktop VMs, rootless daemons, and remote Docker contexts have different on-disk details; Linux paths are conditional examples only.

## 2. Three Storage Planes in a Container

~~~mermaid
flowchart TD
    APP["Application in container"] --> FS["Container filesystem view"]
    IMG["OCI image: manifest/config/layers"] --> IS["Image store"]
    IS --> SNAP["Snapshotter or classic storage driver"]
    SNAP --> LOWER["Image read-only layers"]
    SNAP --> UPPER["Container writable layer"]
    LOWER --> FS
    UPPER --> FS
    VOL["Docker volume<br/>driver: local/plugin"] --> MOUNT["Mount at /data"]
    BIND["Bind mount from host path"] --> BM["Mount at /config"]
    TMP["tmpfs memory-backed"] --> TM["Mount at /tmp"]
    MOUNT --> FS
    BM --> FS
    TM --> FS
~~~

The diagram is a **logical model**. It does not literally describe the directory layout of every backend. Key points:

- **Image layers** are part of the pulled/built artifact; multiple containers can share immutable image layers.
- **Writable layer** holds container-specific modifications; it is usually discarded when the container is removed/recreated.
- **Volume** is an object with an independent lifecycle attached at a path inside the container; Docker manages that object via a volume driver.
- **Bind mount** directly references a source path on the host; Docker does not create a named volume object via a volume driver for it.
- **tmpfs** keeps temporary data in RAM/swap per system semantics; it does not become a persistent volume.

A path appearing inside a container, such as `/data`, **is not enough to know whether data actually lives in an image layer, writable layer, volume, bind mount, or tmpfs**. You must inspect the actual mount configuration.

### 2.1. Example: `/app`, `/tmp`, and `/data`

Suppose an image contains `/app/release.txt`, the app writes a temporary log to `/tmp/worker.log`, and stores orders in a named volume mounted at `/data`:

| Path in container | Example data source | Expected lifecycle |
| --- | --- | --- |
| `/app/release.txt` | File `COPY`ed/`RUN` during image build | Tied to image artifact; unchanged when container is recreated from same image |
| `/tmp/worker.log` | Writable layer if no mount overrides `/tmp` | Tied to container; risks loss on recreate/remove |
| `/data/orders.db` | Named volume `orders-data` | Tied to volume; retained when old container is removed |
| `/etc/app/config.yml` | Bind-mounted file from host | Tied to host file; external changes can take effect immediately |
| `/run/cache` | tmpfs if mounted here | Temporary; not for durable data storage |

**Never decide where data is stored by directory name alone.** `/var/lib/postgresql/data` can accidentally sit on the container writable layer if the volume is misdeclared; `/tmp` can also be tmpfs if configured that way.

## 3. Classic Storage Drivers: Image Layers and Container Writable Layer

In the **classic Docker image store** architecture, a **storage driver** (often also called a graphdriver) manages combining the image's filesystem layers with the container's writable layer.

Examples:

- `overlay2`: based on OverlayFS, using copy-on-write.
- `btrfs`/`zfs`: leverages snapshot and data features of the respective filesystem in supported configurations.
- `vfs`: uses deep copies instead of copy-on-write; simple but consumes much more disk for many workloads.
- `fuse-overlayfs`: plays a role in certain rootless/host environments lacking suitable rootless `overlay2` support.

These are names on the **image/container filesystem plane**, not options for storing Postgres data inside a persistent volume.

### 3.1. OverlayFS and Copy-on-Write

~~~mermaid
flowchart TD
    F["Container sees merged filesystem"] --> M["merged"]
    L1["Image layer A<br/>lowerdir"] --> M
    L2["Image layer B<br/>lowerdir"] --> M
    U["Writable container layer<br/>upperdir"] --> M
    W["Write to file already in lower layer"] --> C["Copy-up to upperdir when needed"]
    C --> U
~~~

With classic `overlay2`, common concepts include:

- `lowerdir`: underlying data layers, usually read-only.
- `upperdir`: container's own writable layer.
- `merged`: unified view of all layers.
- `workdir`: OverlayFS helper directory.

When modifying a file originally in an image layer, OverlayFS can **copy-up** the file into the writable layer before writing. Writing modifications **does not directly modify the shared image layer**. When the container is removed, its writable layer can be discarded while the image remains intact.

### 3.2. Why Should Databases Not Write Directly to the Writable Layer?

- The writable layer is tied to the container's lifecycle; recreation can lose changes not stored on a volume.
- Copy-on-write and layer semantics can introduce overhead for write-heavy workloads.
- Backups/snapshots/data lifecycles are harder to manage properly than with a volume or dedicated storage backend.
- **Application artifacts** must be separated from **persistent business state** so rolling back an image does not accidentally delete data.
- Not all storage drivers provide the same features/quotas and backing filesystem support.

Therefore, **business data that needs to persist long-term must be designed on volumes, controlled bind mounts, or appropriate storage services**, not on the container's writable layer.

### 3.3. Storage Drivers Can Vary Across Hosts

Classic `overlay2` requires a compatible kernel/filesystem. Some XFS setups require `d_type`/`ftype` support. `btrfs`/`zfs` require the corresponding filesystems and administration. Under special conditions, `vfs` works simply, though deep copies are slow and disk-heavy.

**Do not switch drivers just because you heard one is faster.** Check the distro, kernel, backing filesystem, workload, backup capabilities, and compatibility guidance for your actual Docker Engine version.

## 4. Image Store: The Backend Holding Image Metadata, Content, and Snapshots

An **image** is not merely an extracted folder. In the OCI model, an image has a manifest or image index, image configuration, descriptors, and content blobs/layers. The image store organizes them so Docker can pull, list, inspect, and run containers.

Two major backend families:

| Aspect | Classic image store | containerd image store |
| --- | --- | --- |
| Image/container filesystem management | Classic storage/graph driver like `overlay2` | containerd **content store + snapshotters** |
| Typical name in `docker info` | `Storage Driver: overlay2` | `Storage Driver: overlayfs` and `driver-type: io.containerd.snapshotter.v1` |
| Local multi-platform OCI index/manifest list storage | Limited; does not store multi-platform indices in the modern way | Supports multi-platform image indices |
| Provenance/SBOM attestations attached to index | Not retained in the corresponding modern format | Supports index/attestation artifacts |
| Default Linux storage location | Primarily under Docker `data-root`, typically `/var/lib/docker` | Image contents/container snapshots typically under `/var/lib/containerd`; Docker volumes/configs stay in Docker `data-root` |
| Engine default | Common on upgraded older installs | **Fresh Docker Engine 29+ installs** default to containerd store, per Docker Docs |
| Impact when switching backends | Old images/containers may disappear from view | Switching back can reveal old data if not yet deleted |

**Do not infer the backend solely from the Docker CLI version.** The Docker daemon may be an upgraded install still using `overlay2`, Docker Desktop has its own config, or the CLI may point to a remote host.

### 4.1. The containerd Image Store Is Not a "New Volume Driver"

In the containerd backend:

- **Content store** saves image content blobs/metadata in a content-addressed manner.
- **Snapshotter** manages snapshots/unpacked filesystems used to run images/containers.
- **Volume driver** remains a separate Docker volume layer, such as `local` or plugins.

The `overlayfs` snapshotter name and classic `overlay2` driver are both related to OverlayFS technology, but **they should not be treated as the same implementation or disk directory layout**.

### 4.2. Docker Engine 29.0 and Newer Changed the Default

Per current Docker Engine documentation:

- **Fresh installations of Docker Engine 29.0+** use the **containerd image store** by default, aside from certain configuration exceptions.
- **Upgraded machines** from older Engines may continue using the classic storage driver (`overlay2`) until converted.
- **Docker Desktop** manages backend selection within Desktop's own mechanism; do not try to edit Docker daemon files as if it were a plain Linux host.
- `userns-remap` has compatibility limits with the containerd image store in documented Engine versions; verify before migrating.

**There is no rule that "Engine 29 always means containerd store."** Always **read `docker info` from the actual daemon**.

### 4.3. Why Is the containerd Store Useful for BuildKit?

BuildKit/Buildx can produce:

- An OCI image **index** containing multiple platform image manifests.
- Provenance attestations (source and build process details).
- SBOM attestations (software component inventory).

The classic image store does not support storing image indices/attestations the way the containerd store does. Consequently, a `docker buildx build --platform linux/amd64,linux/arm64 --load` workflow on a classic backend may fail to save the full output locally as expected.

**Distinguish the Buildx builder driver** (such as `docker`, `docker-container`) **from the Docker image store**. A builder using the `docker-container` driver can build and **push** multi-platform images to a registry even when the local Docker Engine uses the classic store. However, that does not mean the classic local image store can load a full multi-platform index locally.

### 4.4. The containerd Store May Use More Disk

The containerd image store may retain **both compressed blobs and unpacked snapshots** to enable fast pulls/pushes and container runs. Thus the same image can occupy more disk than on the classic backend in certain scenarios.

**Do not compare sizes from `docker image ls` directly against a directory size and conclude data is missing.** Compression, shared layers, snapshot usage, and caches are calculated differently.

## 5. Identifying the Real Backend via `docker info`

This is a **read-only** command set to run before discussing drivers or data cleanup:

~~~bash
docker context show
docker version
docker info
~~~

Docker Engine output may look like:

~~~text
# Classic backend, illustrative
Storage Driver: overlay2
 Backing Filesystem: extfs

# Containerd backend, illustrative
Storage Driver: overlayfs
 driver-type: io.containerd.snapshotter.v1
~~~

These lines are **illustrative patterns**, not exact output across every distro. Do not identify a backend solely by the word `overlay`.

### 5.1. Filtering Useful Fields

~~~bash
docker info --format 'Server={{.ServerVersion}}'
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'
~~~

If `DriverStatus` contains an entry like:

~~~text
driver-type = io.containerd.snapshotter.v1
~~~

then the daemon is using the **containerd image store/snapshotter path**. If it reports classic `overlay2` with no snapshotter entry, that indicates the classic storage driver.

Template fields/formats can vary by CLI/API version; if a template fails, read plain `docker info`. **Do not edit daemon config just because a field is absent in filtered output.**

### 5.2. Checking Multi-Platform Build Support

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

`docker buildx ls` describes **Buildx builder instances and drivers**. It **does not show the volume driver**. To verify the ability to load image indices/attestations into the local Engine, check both the builder/exporter **and** the image store.

### 5.3. Inspecting Network, Log, and Volume Drivers Separately

~~~bash
docker info --format 'VolumePlugins={{json .Plugins.Volume}}'
docker volume ls
docker plugin ls
~~~

`VolumePlugins` lists **available** volume drivers/plugins, not the "current storage driver," nor does it mean **all volumes use one single driver**. `docker plugin ls` focuses on Docker-managed plugins; results and available external drivers vary by host.

A Docker host can simultaneously contain `local` volumes and plugin-backed volumes while using only **one image storage backend** for the active daemon.

## 6. Volume Driver: Managing Application Data Outside the Writable Layer

A **Docker volume** is a named or anonymous resource provisioned through a **volume driver**. When mounted into a container, it appears at a specific `target`; data in the volume can outlive container removal.

Example:

~~~bash
docker volume create --driver local --name engine-data-lab-004
docker volume inspect engine-data-lab-004
~~~

Conceptual output typically looks like:

~~~json
[
  {
    "Name": "engine-data-lab-004",
    "Driver": "local",
    "Mountpoint": "/var/lib/docker/volumes/engine-data-lab-004/_data",
    "Scope": "local",
    "Options": {},
    "Labels": {}
  }
]
~~~

**The example mountpoint only applies to a standard Linux host.** Docker Desktop has a VM and different paths; rootless Docker Engine has a different `data-root`; plugin volumes may return another mountpoint or be backed remotely.

### 6.1. What Does the `local` Volume Driver Do?

`local` is Docker Engine's default volume driver for standard named volumes. It provides a Docker-managed storage area attached to containers via `--mount type=volume` or Compose `volumes:`.

A local volume:

- Does not live inside the container's writable layer.
- Has its own object/name; manageable via `docker volume ls` and `docker volume inspect`.
- Usually **is not deleted when the container is removed**, absent explicit actions or policies.
- Can be mounted by multiple containers on the same host; **does not automatically provide lock/transaction consistency**.
- **Does not automatically become a distributed shared volume** when multiple Docker hosts have volumes with the same name.

### 6.2. The `local` Driver Does Not Always Mean "Local Disk Only"

The `local` driver can be configured with **driver options** to use host filesystem mounts like NFS, depending on Linux host/kernel and valid options. Illustrative Compose example:

~~~yaml
volumes:
  shared-data:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=192.0.2.20,nfsvers=4,soft,rw"
      device: ":/exports/shared"
~~~

`192.0.2.20` is a **documentation placeholder IP**, not a real NFS server. Do not run without a server, mount policy, credentials, and data-consistency plan. `soft` mounts carry risks for critical write workloads; choose NFS options per your storage team's guidance rather than treating the example line as production config.

**Key takeaway:** `driver: local` identifies the **Docker volume driver**, not proof that data sits on a local SSD; it can be a host filesystem mount managed by the local driver. NFS remains a **remote storage backend** underneath.

### 6.3. Volume Plugins and External Storage

Other plugins/drivers can integrate with storage services, network filesystems, or enterprise volume managers.

A plugin can handle `Create`, `Mount`, `Unmount`, and `Remove` lifecycles and provide a mountpoint for Docker to attach into a container. Snapshots, encryption, replication, multi-host sharing, and failover **depend on each driver**, not every Docker volume automatically.

With plugins, verify:

- Driver name/version and Docker Engine/kernel compatibility.
- Whether the plugin is installed/enabled on the **right host**.
- Storage backend access permissions, service identities, and secrets.
- Data paths, encryption at rest/in transit, snapshot/backup, and restore.
- Concurrent read/write semantics, locks, durability, availability, and error recovery.
- Plugin permissions: some plugins require broad host privileges to mount devices/filesystems.
- `docker volume inspect`/plugin diagnostics and audit policies.

**Do not run `docker plugin install --grant-all-permissions` casually** on shared hosts. Volume plugins expand the trust surface of the Docker daemon.

### 6.4. Volume Driver Is Not Storage Driver

~~~text
Docker Engine image backend:  containerd image store
Snapshotter:                  overlayfs
Volume A:                     driver=local
Volume B:                     driver=third-party-storage-plugin
Container web:                image layers + writable snapshot + mount Volume A
Container db:                 image layers + writable snapshot + mount Volume B
~~~

All of these can be true simultaneously. You neither need nor should change the Docker image backend just to move a DB to a remote volume.

## 7. How Do Named Volumes, Bind Mounts, and tmpfs Differ?

| Property | Named volume | Bind mount | tmpfs |
| --- | --- | --- | --- |
| Docker volume object | Yes | **No** | **No** |
| Uses volume driver | **Yes**, default `local` | No | No |
| Source | Resource managed by volume driver | Specific host path | Memory per tmpfs semantics |
| Survives container recreate | Usually yes if reusing same volume | Yes per host file | No |
| Visible in `docker volume ls` | Yes | Not shown as named volume | Not shown |
| Moving hosts | Must back up/migrate or use supporting backend | Must ensure host path/data exist | Not applicable |
| Use cases | Databases, uploads, app data | Dev source, config files, intentional host paths | Short-lived secrets/cache/scratch when appropriate |
| Risks | Accidental deletion, wrong driver choice | Host path dependency, host permissions, unintended writes | Data lost on stop/remove; memory pressure |
| Related to image storage driver | Independent | Independent | Independent |

### 7.1. Three Illustrative Mount Syntaxes

~~~bash
# Named volume: uses a volume driver
docker run --rm \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  alpine:3.21 ls -la /data

# Bind mount: source is a host path; creates NO Docker volume
docker run --rm \
  --mount type=bind,source="$PWD",target=/source,readonly \
  alpine:3.21 ls -la /source

# tmpfs: temporary area, not a volume driver
docker run --rm \
  --mount type=tmpfs,target=/scratch \
  alpine:3.21 sh -c 'echo temp >/scratch/note; cat /scratch/note'
~~~

These commands assume Bash/Linux/macOS/WSL, the right Docker context, and access to `$PWD`. On Windows PowerShell, path passing syntax may need adjustment. With a remote Docker daemon, the **bind source exists on the daemon host**, not automatically on the CLI machine.

### 7.2. Mounts Can Obscure Image Contents

If an image contains `/data/default.txt`, mounting a volume or bind mount at `/data` can **obscure the image's contents at that path** in the container's filesystem view.

An empty Docker volume mounted for the first time onto a target with pre-existing files can be **populated/copied-up** with initial contents from the image; this differs from bind mounts and can be disabled with `volume-nocopy`.

**Do not confuse "a file disappeared inside the container" with "the image layer was deleted."** The file may simply be obscured by a mount. Inspect `.Mounts` before changing the Dockerfile.

### 7.3. Multiple Containers Sharing a Named Volume Is Not Automatically Safe

A local volume can be mounted into two containers on the same daemon, yet:

- Two processes writing to one SQLite file can contend and require proper locking.
- Database servers do not automatically allow multiple DB processes to write to the same data directory.
- Remote/NFS volumes have different consistency/locking semantics than local filesystems.
- A volume **is not an application-level distributed transaction mechanism**.

Shared storage decisions must rely on data semantics and the storage backend, not merely whether Docker accepts the mount.

## 8. Hands-On: Proving Image Layers, Writable Layers, and Volumes Have Different Lifecycles

This section uses a **dedicated lab** on an authorized Docker host without editing daemon config, storage drivers, or system data.

**Prerequisites:**

- Docker Engine running Linux containers with ability to pull `alpine:3.21`.
- Learner has permission to build/run/inspect on the right Docker daemon.
- Image `engine-store-app:lab004`, volume `engine-data-lab-004`, and container `engine-store-one-004` do not belong to any other workload.
- Dedicated lab directory; shell commands below use Bash.
- **Do not run on production/shared hosts** without permission confirming resource scope.

### 8.1. Dockerfile: Create a File in an Image Layer

In a dedicated `engine-storage-lab` directory, create `Dockerfile`:

~~~dockerfile
FROM alpine:3.21

RUN mkdir -p /app /data \
    && printf 'image-release-v1\n' > /app/release.txt

CMD ["sh", "-c", "cat /app/release.txt && sleep 3600"]
~~~

Build:

~~~bash
docker build -t engine-store-app:lab004 .
docker image inspect engine-store-app:lab004 \
  --format 'ImageID={{.Id}}'
~~~

`/app/release.txt` lives inside the built image. The `RUN` build step creates an **image filesystem layer**; it does not create a Docker volume.

### 8.2. Create a Volume Using the `local` Driver

~~~bash
docker volume create \
  --driver local \
  --label lesson=engine-store-004 \
  engine-data-lab-004

docker volume inspect engine-data-lab-004
~~~

Verify `Driver: local` in the output. **Do not infer the Docker Engine `Storage Driver` from `docker volume inspect`.**

### 8.3. Run the Container and Write to Two Locations

~~~bash
docker run -d \
  --name engine-store-one-004 \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  engine-store-app:lab004

docker exec engine-store-one-004 \
  sh -c 'echo layer-temporary > /tmp/container-only.txt; echo volume-persistent > /data/state.txt'

docker exec engine-store-one-004 \
  sh -c 'cat /app/release.txt; cat /tmp/container-only.txt; cat /data/state.txt'
~~~

Expected output:

~~~text
image-release-v1
layer-temporary
volume-persistent
~~~

At this point, all three files are **visible inside the same container**, yet do not share the same origin or lifecycle.

### 8.4. Observe Mounts and Writable Size

~~~bash
docker inspect engine-store-one-004 \
  --format 'Mounts={{json .Mounts}}'

docker inspect engine-store-one-004 \
  --format 'GraphDriver={{json .GraphDriver}}'

docker ps -s --filter name=engine-store-one-004
docker system df -v
~~~

`.Mounts` typically lists volume `engine-data-lab-004` with `Type=volume`, `Destination=/data`, and `Driver=local`.

`GraphDriver` reflects some container/image filesystem backend metadata; output/fields may differ or be empty on the containerd image store. **Do not use `.GraphDriver` to identify the volume driver.**

`docker ps -s` displays writable layer size per CLI support, **not including full named volume data**. To assess volume size, use volume driver/backend tools/metrics, not container `SIZE`.

### 8.5. Remove the Container, Keep the Volume

Only after verifying the exact lab container name:

~~~bash
docker rm -f engine-store-one-004

docker volume ls --filter name=engine-data-lab-004
docker volume inspect engine-data-lab-004
~~~

`docker rm` deletes the container and its writable layer, yet does not delete the named volume in this example.

### 8.6. Create Another Container from the Same Image and Volume

~~~bash
docker run --rm \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  engine-store-app:lab004 \
  sh -c '
    cat /app/release.txt
    if test -e /tmp/container-only.txt; then
      echo unexpected-container-file
    else
      echo writable-layer-file-is-gone
    fi
    cat /data/state.txt
  '
~~~

Output:

~~~text
image-release-v1
writable-layer-file-is-gone
volume-persistent
~~~

**Experimental conclusions:**

1. The image layer remains because the image still exists.
2. The file written only to the old container's writable layer is gone in the new container.
3. The file in the named volume remains because the volume has an independent lifecycle and was remounted.
4. Storage driver/image store **does not govern named volume deletion policies**.

### 8.7. Controlled Lab Cleanup

Keep the volume if continuing to the Compose exercise below. If you want to discard the dummy data and are certain the volume **was created by this lab and is attached to no other container**, run:

~~~bash
# Read status first; the rm command below deletes the dummy data inside the volume
docker volume inspect engine-data-lab-004

# Run only after completing the lab and confirming the data is no longer needed
docker volume rm engine-data-lab-004
~~~

**Do not delete `/var/lib/docker/volumes/...` from the shell to "clean up quickly"**; use only Docker API/CLI and back up if needed. Do not run `docker volume prune` on a shared host because its scope extends beyond a single volume.

## 9. Compose Lab: Daemon Image Store and Service Volume Driver

Docker Compose declares the volume driver in the **application model**, without changing the Docker daemon's storage driver/image store.

Example `compose.yaml` placed in the lab directory where the image was built:

~~~yaml
name: engine-storage-compose-004

services:
  app:
    image: engine-store-app:lab004
    command: ["sh", "-c", "cat /app/release.txt; sleep 3600"]
    read_only: true
    tmpfs:
      - "/tmp:rw,nosuid,noexec,size=8m,mode=1777"
    volumes:
      - type: volume
        source: app_data
        target: /data
    security_opt:
      - "no-new-privileges:true"

volumes:
  app_data:
    driver: local
    labels:
      lesson: engine-store-004
~~~

**Observing the layers:**

- `image: engine-store-app:lab004`: Docker looks up the image in the **image store of the daemon** selected by CLI/Compose.
- `read_only`: runtime policy for the container root filesystem. This lab keeps the image's default user (root) so writing to a newly initialized volume works simply; **this is not a recommended permission setup for production**.
- `tmpfs`: temporary scratch space separate from the writable layer.
- `services.app.volumes`: attaches the volume to the service at `/data`.
- `volumes.app_data.driver: local`: **Docker volume driver**, not a snapshotter.
- The top-level volume is created by Compose with a project-scoped name (something like `engine-storage-compose-004_app_data`), unless a custom `name:` is specified.

### 9.1. Inspect the Compose Model

~~~bash
docker compose config --quiet
docker compose config
docker compose config --volumes
~~~

Remember `docker compose config` only shows the **effective model**; it does not prove the volume already exists, is mounted from the right source, or is writable by UID 10001.

### 9.2. Run and Verify the Volume

~~~bash
docker compose up -d app
docker compose ps

docker compose exec app \
  sh -c 'id; cat /app/release.txt; echo durable-compose >/data/state.txt; cat /data/state.txt'

docker compose ps -q app

docker inspect "$(docker compose ps -q app)" \
  --format '{{json .Mounts}}'
~~~

**Practical note:** A new volume is often created/mounted by Docker with root ownership or backend-dependent permissions. The lab uses the default root user so writing to a new `local` volume works immediately. **In production, run apps as a non-root UID/GID**, initialize volume ownership/ACLs via a controlled init job or storage provisioning workflow, and inspect `id`, `ls -ld /data`, and `.Mounts`. Switching the service to `user: "10001:10001"` without preparing source permissions can cause write failures even though `read_only: true` applies only to the root filesystem. Never fix this with `chmod 777` or `--privileged`.

### 9.3. `down` and `down --volumes` Differ

~~~bash
docker compose ps
docker compose down
~~~

Standard `down` stops and removes service containers and project-created networks, **without automatically deleting named volumes**.

~~~bash
# DO NOT run on volumes containing real data
docker compose down --volumes
~~~

The `--volumes` flag requests deleting volumes defined in the project (and anonymous volumes attached to containers) per Compose semantics, which can **destroy business data**. An `external: true` volume lives outside the project lifecycle and is normally not managed/deleted by Compose this way.

### 9.4. External Volumes Mark a Different Administrative Boundary

~~~yaml
services:
  db:
    image: postgres:17
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
    external: true
    name: organization-postgres-data
~~~

This is an illustrative snippet, **not a complete Postgres stack** (missing credentials, readiness, backups, policies). `external: true` requires the volume to exist with its lifecycle managed externally. It does not set up replication, backups, or a remote driver on its own.

## 10. Do Not Confuse Volume Drivers with Other Driver Types

`docker info` can simultaneously list:

~~~text
Storage Driver: overlayfs
 driver-type: io.containerd.snapshotter.v1

Plugins:
 Volume: local
 Network: bridge host overlay ...
 Log: json-file local journald ...

Buildx builder driver:
 docker / docker-container / remote / kubernetes ...
~~~

These four uses of "driver" serve completely different purposes:

| Term | What does it manage? | Inspection tool |
| --- | --- | --- |
| **Classic storage driver** | Image layers and container writable layers in legacy backend | `docker info`, `.GraphDriver` when available |
| **containerd snapshotter** | Unpacked filesystem snapshots used with containerd image store | `docker info` `driver-type`, containerd config |
| **Volume driver** | Docker volumes and mount source lifecycle | `docker volume inspect`, `docker info` plugins |
| **Buildx builder driver** | Where BuildKit builders run and exporter/capabilities | `docker buildx ls` |
| **Network driver** | Network connectivity/topology | `docker network inspect` |
| **Logging driver** | Capturing/writing container logs | `docker info`, `docker inspect .HostConfig.LogConfig` |

For example, **`docker buildx ls` showing `docker-container` does not mean the volume driver is `docker-container`**. **`Log: local` is also not `Volume: local`**; they merely share a configuration name across unrelated subsystems.

### 10.1. Docker BuildKit Cache Is Another Storage Layer

Dockerfile/BuildKit maintains cache for build steps, and `RUN --mount=type=cache` can persist data across builds per builder policy. This cache **is not equivalent** to a Docker named volume and is not a container runtime writable layer.

~~~bash
docker buildx ls
docker buildx du
docker system df -v
~~~

Depending on the builder driver, cache may reside in a dedicated BuildKit environment. Hence removing an image does not necessarily free all build cache, and deleting a volume is not how you clean BuildKit cache.

**Do not call `docker builder prune` or `docker buildx prune` before checking active builder/CI workloads and cleanup goals.**

## 11. Where Data Lives on Disk: Docker `data-root` and Containerd Root

On a common default Linux Docker Engine installation:

~~~text
Classic storage driver:
  /var/lib/docker/
    image/
    overlay2/              # if using classic overlay2
    containers/
    volumes/
    buildkit/              # depends on daemon/builder

containerd image store:
  /var/lib/containerd/     # image content + snapshots (typical default)
  /var/lib/docker/         # volumes, configs, other Docker metadata
~~~

**This is a conceptual map**, not a guaranteed directory listing for every Docker version/distro. Never open or modify those directories to "fix metadata."

### 11.1. `data-root` Does Not Necessarily Move All Images

In the classic backend, Docker daemon `data-root` determines most Docker storage, defaulting to `/var/lib/docker` on Linux.

For the containerd image store, Docker Docs state clearly:

- Image contents/container snapshots are stored under the **containerd data root**, usually `/var/lib/containerd`.
- Volumes and certain other daemon data remain in Docker `data-root`.
- Changing Docker daemon `data-root` **does not automatically move the containerd data root**.

Therefore, if you move Docker `data-root` to another drive yet the system drive still fills up, check where the containerd store is still writing. Changing the **containerd root** requires separate administration, migration/backup, and proper containerd configuration—not just editing one `dockerd` JSON key.

### 11.2. Docker Desktop and Rootless Differences

- Docker Desktop runs the Linux engine and storage inside a VM/disk image per OS and Desktop configuration; host paths do not directly expose `/var/lib/docker`.
- Rootless Docker uses dedicated data paths under home/XDG data directories or corresponding install locations.
- A Docker context pointing to a remote host means all those paths are **paths on the daemon host**, not on the laptop running the CLI.

Do not run `du -sh /var/lib/docker` on your laptop to explain disk usage of a **remote Docker daemon**.

### 11.3. Why Never Edit Files Directly Under `data-root`?

Docker/containerd manage content hashes, reference counts, layer/snapshot metadata, mount states, GC, and file ownership. Manually deleting an `overlay2`, `volumes`, or containerd blob directory can leave metadata inconsistent and corrupt data.

**Manage data via Docker API/CLI, official snapshots/backups, and controlled daemon shutdown procedures.** In production, always run restore tests and prepare a rollback plan before any migration.

## 12. Switching Image Stores Can Make Images/Containers "Disappear"

This is a notable operational risk when migrating from classic `overlay2` to the containerd image store.

### 12.1. Symptom

Before the change, the Docker daemon reports:

~~~text
Storage Driver: overlay2
Images: 50
Containers: 14
~~~

After enabling the containerd image store and restarting the daemon, `docker image ls` or `docker ps -a` may show **fewer items or nothing**.

**Do not rush to conclude all images/containers were physically deleted.** Docker Docs explain that switching backends can temporarily **hide images/containers belonging to the previous backend**. Switching back while the old data remains untouched can make them reappear.

### 12.2. Explanatory Config Example — DO NOT Run in Lab

An upgraded Docker Engine can enable the containerd image store via daemon config:

~~~json
{
  "features": {
    "containerd-snapshotter": true
  }
}
~~~

Docker documentation requires editing daemon configuration and restarting the Engine to apply the change. **Do not edit `/etc/docker/daemon.json` or restart the Docker daemon on a shared/production host in this lesson.** Restarting can disrupt workloads, and switching backends hides a set of containers/images.

This is a **migration item requiring change control**, not a per-container runtime flag.

### 12.3. Minimal Runbook Before Switching Backends

1. Confirm **Docker context/daemon**, Engine version, `Storage Driver`, `DriverStatus`, Docker root, and containerd root.
2. Inventory images, containers, build caches, volumes, plugin dependencies, and Compose projects.
3. Record OCI digests of release images; ensure images can be re-pulled from a registry or properly exported before changing.
4. **Back up application data in volumes and bind mounts separately**; do not equate image backups with database backups.
5. Check free disk space because both backends may temporarily hold separate data areas in parallel.
6. Assess containerd store compatibility, `userns-remap`, runtime, Buildx, and Docker Desktop/rootless constraints.
7. Establish a maintenance window, restore tests, and a clear rollback plan.
8. Test the conversion in staging with the same kernel/filesystem as production.
9. After switching backends, verify `docker info`, images, manifests, containers, volumes, mounts, networking, health, and data.
10. Do not delete old storage directories until migration and retention policies are confirmed.

**A common strategy is pushing images to a registry first so they can be re-pulled by digest**, while persistent data is backed up/migrated via dedicated volume/storage procedures. Image layers and volume data are not the same kind of resource to move.

### 12.4. Do Not Treat Missing Images as Permission to Delete Safely

After a switch, if `docker image ls` looks empty, do not run bulk `prune` or wipe `/var/lib/docker` to "free junk." Old backend data may still be needed for rollback. Understand which backend is active and follow the migration plan before performing cleanup.

## 13. Observing Disk Usage at the Right Layer

A container writing very little to its writable layer can still fill up a Docker host via **image blobs, build cache, named volumes, or remote storage cache**.

### 13.1. Safe Inventory Commands

~~~bash
docker context show
docker info --format 'StorageDriver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'

docker system df
docker system df -v

docker image ls
docker container ls -a --size
docker volume ls

docker buildx ls
docker buildx du
~~~

`docker system df -v` can break down image/container/volume/cache usage per Docker's records, yet **is not necessarily a complete physical measurement across every backend/plugin/remote storage**. Never add numbers that may include shared layers or compressed/uncompressed representations directly to guess physical disk usage.

### 13.2. Why Does `docker ps --size` Not Measure Volumes?

`docker ps -s` and `docker container ls -a --size` focus on container writable layer/virtual sizes per CLI reporting. **Data written by applications to named volumes is not part of the container's writable layer**, so it can be huge while container `SIZE` stays tiny.

For instance, a 200 GB DB volume and a 500 MB image do not mean `docker ps -s` reports 200.5 GB. Check volume/backend metrics separately.

### 13.3. Containerd Compressed and Unpacked Layer Data

The containerd store may keep:

- Compressed content blobs fetched from registries.
- Unpacked filesystem snapshots for runtime.
- Content/snapshots shared across multiple images/containers.
- System-dependent metadata/attestations and caches.

Consequently, **image store usage can grow after migration** without adding much application data. Plan capacity separately for the containerd root instead of assuming Docker `data-root` covers everything.

### 13.4. Where Does Data Managed by a Volume Plugin Live?

With a remote storage plugin, Docker's `Mountpoint` may simply be a host mountpoint while actual bytes live on an NFS/SAN/object-backed service. `df -h` inside the container may reflect the mounted filesystem, while true capacity/quotas/metrics must come from the backend.

Do not run `du` over plugin mountpoints as a standard backup/check mechanism; it can incur heavy I/O, fail with permission denied, or miss storage-service snapshots/metadata.

## 14. Disk Cleanup: What Gets Pruned and What Are the Risks?

| Object | Related command | Caveats to note |
| --- | --- | --- |
| Dangling images | `docker image prune` | Not a volume-deletion command |
| Unused images | `docker image prune -a` | May remove images still needed for rollback despite no container references |
| Stopped containers | `docker container prune` | Deletes writable layers of stopped containers |
| Builder cache | `docker builder prune`, `docker buildx prune` | May slow subsequent builds; does not delete data volumes |
| Unused volumes | `docker volume prune` and `--all` option if CLI supports | May **destroy business data** even when not attached to a container |
| Compose volumes | `docker compose down -v` | Deletes project-scoped volumes per Compose semantics |
| Multiple object types | `docker system prune` | Cleans images/containers/networks/cache; `--volumes` widens deletion scope |

**Do not run prune commands in this lesson.** They are listed only to contrast scopes. When production cleanup is required:

1. Read `docker system df -v`, `docker volume ls`, `docker ps -a`, labels, backups, and ownership.
2. Confirm object type, project, tenant, and retention policy.
3. Ensure no rollback image or backup volume is sitting in an "unused" state.
4. Filter intentionally or delete by **verified object name/ID**, rather than pruning the entire host.
5. Re-measure disk/backend usage afterward and record an audit log.

Version note: current Docker Engine documentation describes `docker volume prune` as targeting unused anonymous volumes by default, whereas `--all` can include unused named volumes. **Check `docker volume prune --help` on your exact CLI version** before relying on deletion semantics.

## 15. Data Access Permissions and Risks of Volume Plugins

### 15.1. The Docker Daemon Holds High Host Privileges

Users authorized to control a standard Docker daemon can create containers with host bind mounts and other sensitive capabilities. Never treat `docker volume create` as harmless if that user can also create privileged containers or mount sensitive host paths.

Docker socket/API access, rootless mode, authorization plugins, and host security policies must be designed alongside storage.

### 15.2. Volumes Do Not Automatically Encrypt Data

`driver: local` **does not guarantee encryption at rest**. If encryption is required, evaluate filesystem/block-device encryption, cloud KMS, storage backend encryption, or application-level encryption per your threat model.

If a volume plugin advertises "encrypted," understand its key lifecycle, IAM, disk/transport encryption, backup copies, and failure modes. Never assume data protection from a driver name alone.

### 15.3. NFS/Remote Volumes Have Dedicated Security Requirements

- Never hard-code passwords/tokens in Compose `driver_opts` or CLI commands that can surface in shell history, inspect output, or logs.
- Control network access, NFS export permissions, IAM/service accounts, and auditing.
- Evaluate write synchronization, `fsync`, locking, split-brain, and failure recovery.
- Ensure all hosts use the exact same source/export and policies; matching volume names **are not enough**.
- Handle backup/restore/retention at the storage backend layer, not just at the Docker container level.

### 15.4. SELinux/AppArmor and Volume Permissions

A properly attached bind mount or volume can still fail with `Permission denied` due to:

- Mismatched UID/GID/mode bits/ACLs.
- SELinux label or AppArmor policy denial.
- Filesystem mounted read-only.
- Volume plugin not granting appropriate mount permissions.
- `userns-remap`/rootless UID mapping.
- Host filesystem or network storage policies.

Never solve this with `chmod 777`, `--privileged`, or `:Z` on system directories. Identify the mount source and blocking mechanism before making minimal permission adjustments.

## 16. Troubleshooting: From Symptom to the Right Component

| Symptom | What to consider | First command/diagnostic |
| --- | --- | --- |
| `docker info` reports `overlay2` | Classic image store/graphdriver | `docker info`, backing filesystem, daemon version |
| `docker info` reports `overlayfs` | Likely containerd snapshotter | Check `driver-type: io.containerd.snapshotter.v1` |
| `docker volume inspect` reports `Driver: local` | Named volume uses local volume driver | Do not infer image storage backend |
| `docker image ls` empty after enabling snapshotter | Old backend images/containers hidden | Check backend switch; do not prune |
| Multi-platform image `--load` fails | Classic store does not retain multi-platform indices | Image store, Buildx driver, `--push` |
| Attestation/SBOM missing on local image | Store/exporter lacks OCI index support | Check containerd store/registry |
| Root disk fills after pulling images | containerd content/snapshots in separate root | `docker info`, containerd root, disk usage |
| DB loses data after recreate | DB wrote to writable layer or mount changed | `docker inspect .Mounts`, volume name |
| `docker ps -s` small yet disk still full | Volumes, image blobs, or build cache large | `docker system df -v`, volume/backend metrics |
| `docker volume ls` does not show bind mount | Bind mount is not a volume object | Inspect container `.Mounts`, source path |
| New Compose volume has unexpected name | Project name prefix or `name:` override | `docker compose config`, `volume ls` |
| `volume is in use` on `rm` | Running/stopped container still references it | `docker ps -a`, inspect mounts |
| Plugin driver not found | Not installed/enabled on the right host | `docker plugin ls`, `docker info` |
| Remote volume mount timeout | Backend network, IAM, DNS, mount options | Plugin logs, host/driver connectivity |
| Container gets `Permission denied` writing volume | UID/GID, read-only, LSM, plugin policy | `id`, `ls -ld`, `inspect .Mounts`, audit |
| File present in image yet "missing" at runtime | Mount obscured image content at target | `docker inspect .Mounts`, image filesystem |
| Empty volume suddenly contains files | Initial mount volume population | Check image target contents, `volume-nocopy` |
| Same volume name on two hosts has different data | Local volumes are per-daemon | Verify Docker context, driver/backend |
| `docker compose down -v` deletes database | Volumes removed per project scope | Backup/restore; no blind recreation |
| Slow builds after prune | BuildKit cache was deleted | `docker buildx du`, CI cache strategy |
| Daemon fails to start after editing storage config | Incompatible JSON/backend/filesystem | Daemon logs, rollback change, storage runbook |
| Docker Desktop path differs from Linux host | Data resides inside VM | Docker Desktop settings/VM storage diagnostics |
| Rootless driver differs from rootful host docs | Different filesystem/kernel/userns | `docker info`, rootless mode docs |
| Volume plugin reports inaccurate size | Remote backend outside local Docker accounting | Plugin/storage service metrics |

### 16.1. Fast Read-Only Investigation Sequence

~~~bash
# 1. Which daemon are we talking to?
docker context show
docker version

# 2. Image store / snapshotter / data-root
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'

# 3. Available volume drivers and volume objects
docker info --format 'VolumePlugins={{json .Plugins.Volume}}'
docker volume ls
docker volume inspect VOLUME_NAME

# 4. What mounts does the container actually use?
docker inspect CONTAINER_NAME \
  --format 'Mounts={{json .Mounts}}'

# 5. Space usage for images, containers, volumes, and builder cache
docker system df -v
docker buildx ls
docker buildx du
~~~

`VOLUME_NAME` and `CONTAINER_NAME` are placeholders. Substitute real object names and verify Docker context first. `docker inspect .Mounts` can reveal **host source paths**; protect output in sensitive environments.

### 16.2. Diagnostic Flow

~~~mermaid
flowchart TD
    S["Disk/data/driver incident"] --> Q{"Which object has the issue?"}
    Q -->|"Images / layers / local multi-platform"| I["docker info DriverStatus<br/>classic or containerd store?"]
    Q -->|"/data inside container"| V["docker inspect .Mounts<br/>volume, bind, or writable layer?"]
    Q -->|"Build cache"| B["docker buildx ls / du"]
    I --> II{"Recent backend switch?"}
    II -->|Yes| H["Old images/containers may be hidden<br/>Do not prune; use migration runbook"]
    II -->|No| IM["Check image digest,<br/>exporter/store/disk usage"]
    V --> VV{"Type=volume?"}
    VV -->|Yes| VD["docker volume inspect<br/>Driver, Options, Scope, permissions"]
    VV -->|No| BD["Check bind source, tmpfs,<br/>writable layer, and lifecycle"]
    VD --> VALID["Verify backups, data,<br/>permissions, and runtime"]
    BD --> VALID
    IM --> VALID
    H --> VALID
    B --> VALID
~~~

**"Disk full" and "data lost" incidents require separate investigation paths.** Cleaning image layers will not fix a remote volume permission error; changing a volume driver will not make the classic image store support multi-platform attestations.

## 17. Choosing Storage Solutions by Workload Type

| Workload | Starting option | Rationale |
| --- | --- | --- |
| Stateless Web API | Image layers + minimal writable layer, tmpfs for scratch if needed | State lives in external services; easy recreate |
| Reconstructible Redis cache | Volume if persistence desired; tmpfs if truly ephemeral | Clarify persistence/restore requirements |
| PostgreSQL/DB | Verified named volume/backend | Preserves data across container lifecycles |
| Large uploads | Volume or object storage depending on architecture | Backups, scalability, and sharing |
| Dev source code | Bind mount from host | Hot reload; unsuitable as default for immutable production |
| Short-lived runtime secrets | Docker/Compose secrets or secret manager, optionally tmpfs | Never embed credentials in image/writable layers |
| Multi-host shared data | Storage driver/plugin/backend with proven multi-host semantics | Matching local volume names do not create shared storage |
| Multi-platform CI builds | Registry push or containerd image store + suitable Buildx builder | Image index/attestation support |
| Temporary CI build files | BuildKit cache, scoped build contexts | Separate build cache from runtime volumes |
| Logs | stdout/stderr and logging pipeline | Avoid unbounded writes to the writable layer |

**There is no single "fastest driver" for all systems.** Benchmark according to I/O patterns (random writes, `fsync`, many small files, metadata ops), durability, backups, security, cost, and kernel/filesystem constraints.

### 17.1. Making Image Store Decisions

Choosing between the classic and containerd image stores is a **daemon-level decision**, not a per-container flag. If you need local multi-platform image indices, attestations/provenance/SBOMs, and snapshotter capabilities, the containerd store offers clear advantages.

If a host is running stably on classic with compatibility constraints, plan a migration rather than switching mid-day. Fresh Docker Engine 29+ installs already default to containerd, so **a new host with no legacy data needs no "migration."**

### 17.2. Making Volume Driver Decisions

Practical questions:

- Must data survive container removal/recreation?
- Is data shared across hosts or confined to one daemon?
- What are the capacity, IOPS/latency, and consistency requirements?
- What are snapshot, backup/restore, and RPO/RTO capabilities?
- What are UID/GID, rootless/userns, SELinux, encryption, and network access requirements?
- How is the driver/plugin updated, supported, and audited?
- Is object storage or a managed database needed **instead of a filesystem volume**?

The `local` volume driver is a sensible choice for many single-host workloads; remote/plugin backends should be added only when genuinely required and supportable.

## 18. Self-Check Questions

1. **What do classic storage drivers manage?** Image layers and container writable layers.
2. **What is an image store?** The backend organizing image metadata/content and filesystem snapshots for pull/build/run.
3. **What does a volume driver manage?** Volumes and mount lifecycles for application data.
4. **Can `overlay2` and `local` coexist on one host?** Yes; `overlay2` for classic images, `local` for volumes.
5. **Is `overlayfs` in the containerd store identical to classic `overlay2`?** No; both relate to OverlayFS, yet are different subsystems/implementations.
6. **Which image store do fresh Engine 29+ installs use by default?** The containerd image store per Docker Docs, barring configuration exceptions.
7. **Does upgrading to Engine 29 from an older version always switch to containerd?** No; upgraded hosts may keep classic `overlay2`.
8. **What `docker info` signal shows the containerd snapshotter is active?** `driver-type: io.containerd.snapshotter.v1`.
9. **Does `docker volume inspect` reporting `Driver: local` identify the image store?** No.
10. **Why can the containerd store require more disk than classic?** It may retain both compressed blobs and unpacked snapshots.
11. **Does an empty `docker image ls` after switching backends prove data was deleted?** No; old backend images/containers may simply be hidden.
12. **Does Docker `data-root` automatically move the containerd content store?** No under current Engine/containerd configuration.
13. **Is Docker Desktop storage always `/var/lib/docker` on the laptop?** No; the Linux Engine usually runs inside a VM.
14. **Why is heavy writing by an app to the writable layer risky?** Data is tied to the container and lost on recreate; plus COW overhead.
15. **Is data in a named volume lost on `docker rm`?** Usually not; volume objects have an independent lifecycle.
16. **How do `docker compose down` and `down -v` differ?** `-v` requests deleting project-scoped volumes per Compose semantics.
17. **Are bind mounts listed by `docker volume ls`?** No.
18. **Is tmpfs a Docker volume driver?** No.
19. **Can a `local` volume driver use NFS underneath?** Yes, with appropriate `driver_opts`/mount configuration.
20. **Do volume plugins provide multi-host replication by default?** No; it depends on the driver/backend.
21. **Does using the same local volume name on two Docker hosts share data?** No.
22. **Does `docker ps -s` measure all volume data?** No.
23. **Why can `docker system df` differ from physical disk usage?** Shared layers, compression, backend/cache/remote plugin semantics.
24. **Which command shows the volume driver of a specific volume?** `docker volume inspect VOLUME_NAME`.
25. **Which command shows what mounts a container is using?** `docker inspect CONTAINER_NAME` with `.Mounts`.
26. **Which driver does `docker buildx ls` display?** Buildx builder drivers, not volume drivers.
27. **Is a BuildKit cache mount a persistent runtime volume?** No; build cache has a separate lifecycle.
28. **Why might a file inside an image "disappear" when mounting a volume?** The mount target can obscure image contents.
29. **Can an empty volume be populated from an image target?** Yes under appropriate default conditions; `volume-nocopy` can prevent it.
30. **Do two containers writing to one volume automatically stay consistent?** No.
31. **Why never manually delete `overlay2`/`containerd` folders?** Docker/containerd manage content, refs, and metadata; manual edits easily corrupt data.
32. **How does a remote Docker context affect interpreting host paths?** Source paths and storage belong to the daemon host.
33. **Is switching image stores a way to migrate DB data?** No; volumes need separate backup/migration.
34. **Why is running `docker volume prune` on a shared host dangerous?** It may delete unattached volume data that is still needed.
35. **Does a `local` volume automatically provide encryption at rest?** No.
36. **If a volume mount gets `Permission denied`, is the storage driver definitely broken?** No; it may be UID/GID, SELinux, AppArmor, read-only, or plugin policy.
37. **Do `volume=local` and `log driver=local` mean the same thing?** No; different subsystems.
38. **To retain image attestations locally, what must you check?** Buildx exporter/builder and a containerd-capable image store.
39. **Before switching a production image store, what is needed first?** Inventory, backups, compatibility, disk capacity, maintenance/rollback plan.
40. **What is the three-layer mental model?** Image store/storage driver manages artifacts and root filesystem layers; volume driver manages persistent application volumes.

## 19. Official References

- [Docker Docs – Storage drivers](https://docs.docker.com/engine/storage/drivers/): classic image layers, writable layers, and differences from volumes.
- [Docker Docs – Select a storage driver](https://docs.docker.com/engine/storage/drivers/select-storage-driver/): `overlay2`, rootless, backing filesystems, and backend selection.
- [Docker Docs – OverlayFS storage driver](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/): lower/upper/merged, copy-on-write, and warnings against editing `/var/lib/docker`.
- [Docker Docs – containerd image store](https://docs.docker.com/engine/storage/containerd/): Docker Engine 29+ fresh installs, snapshotters, attestations, data roots, and migration visibility.
- [Docker Docs – Docker daemon configuration](https://docs.docker.com/engine/daemon/): Docker `data-root` and containerd data location.
- [Docker Docs – Docker Engine 29 release notes](https://docs.docker.com/engine/release-notes/29/): default containerd image store and exceptions.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): creating, inspecting, volume copy-up, lifecycle, and volume drivers.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): source paths and differences from volumes.
- [Docker Docs – tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary, memory-backed mounts.
- [Docker Docs – Volume plugins](https://docs.docker.com/engine/extend/plugins_volume/): plugin interface, driver operations, and mountpoints.
- [Docker Docs – Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): `driver`, `driver_opts`, `external`, lifecycle.
- [Docker Docs – Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): image/container/volume/cache cleanup scopes.
- [Docker Docs – Docker system df](https://docs.docker.com/reference/cli/docker/system/df/): image/container/volume/build cache statistics.
- [Docker Docs – Buildx builder drivers](https://docs.docker.com/build/builders/drivers/): distinguishing builder drivers from image stores.
- [Docker Docs – Multi-platform images](https://docs.docker.com/build/building/multi-platform/): image indices and supported backends.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM and image-store/exporter compatibility.

**Mental model:** **A storage driver (classic) or containerd snapshotter manages image layers and the container's writable layer; the image store is where Docker organizes image content/metadata; a volume driver manages Docker volumes for application data.** Fresh Docker Engine 29+ installs typically use the **containerd image store** with snapshotters, while upgraded hosts may still use `overlay2`; both can still use the **`local` volume driver**. Read `docker info` to check the image backend, `docker volume inspect` to check a volume's driver, and `docker inspect .Mounts` to see where container data actually comes from. **Switching image backends is not volume data migration; cleaning images/caches never replaces backups and persistent data governance.**
