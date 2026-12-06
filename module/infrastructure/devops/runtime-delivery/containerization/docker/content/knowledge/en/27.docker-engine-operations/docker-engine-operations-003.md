# Where Docker Stores Data and the Boundary with Container Paths

## Objectives and Context

In the **Docker Engine Operations** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, an application packaged into a Docker image can run inside a container, use networks, mount volumes, and be orchestrated with Docker Compose. However, in day-to-day operations, we still have to answer very practical questions:

- Where do pulled images, container writable layers, logs, named volumes, and build cache actually reside on the **Docker daemon host**?
- Why does `docker exec` see `/app/data` when `/app/data` does not necessarily exist on the host?
- When declaring `./data:/app/data`, on which machine is `./data` resolved, and which namespace does `/app/data` belong to?
- Does `docker info` reporting `Docker Root Dir: /var/lib/docker` mean **every byte** of Docker data lives there?
- Why does removing and recreating a container lose files in the writable layer while a named volume preserves data?
- How do you identify the storage backend, volume location, cause of a full disk, or "missing" data **without manually editing or deleting Docker's internal directories**?

This document focuses on the **boundary between host paths, the Docker Engine, and the container's filesystem view**, while also covering practical differences across Linux rootful/rootless, Docker Desktop, remote Docker daemons, and Docker Engine using the containerd image store.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **Docker client**, **Docker daemon host**, **data-root**, **containerd root**, **container filesystem path**, and **mount source/target**.
2. Use `docker context show`, `docker info`, `docker system df -v`, `docker inspect`, and `docker volume inspect` to observe where Docker manages data.
3. Explain image layers, container writable layers, copy-on-write, storage drivers or containerd snapshotters, and the merged filesystem view.
4. Know that Linux rootful commonly uses `/var/lib/docker`, rootless and Docker Desktop use different storage models, and Windows containers have their own default locations.
5. Understand the change from Docker Engine 29 onward: the **containerd image store** on fresh installations can store image contents/snapshots under `/var/lib/containerd` instead of everything inside Docker's `data-root`.
6. Distinguish named volumes, anonymous volumes, bind mounts, and tmpfs; read a container's `.Mounts` and a volume's `Mountpoint`.
7. Demonstrate in a lab environment that files in a writable layer, a named volume, and a bind mount have **different lifecycles**.
8. Recognize when a bind mount obscures pre-existing image data and distinguish the `source` on the host from the `target` inside the container.
9. Investigate disk pressure caused by image layers, stopped containers, volumes, BuildKit caches, container logs, or containerd data **without using `rm -rf` on internal Docker directories**.
10. Evaluate plans for migrating `data-root`, backup/restore, permission boundaries, log rotation, and protecting stateful data.

> **First principle:** A container path like `/app/data` is a **path inside the filesystem view seen by the container**. It is not an absolute host address. You must determine **what is mounted there**, **which daemon performs the mount**, and **which lifecycle the data belongs to** before concluding where it lives or whether it can be deleted.

## 1. Three Path Perspectives: Client, Daemon Host, and Container

The Docker CLI may run on a laptop while the Docker daemon (`dockerd`) runs on a separate Linux server. Containers run on the daemon host, not necessarily on the client host. Therefore, "current path" does not mean the same thing in all three places.

```mermaid
flowchart LR
    CLIENT["Docker CLI / Compose<br/>laptop or CI runner"] -->|"Docker Engine API<br/>context / SSH / TLS / socket"| DAEMON["Docker daemon host<br/>Docker data-root / containerd root"]
    DAEMON --> STORE["Image contents + snapshots<br/>volume metadata + logs"]
    DAEMON --> RUN["Container filesystem view"]
    HOST["Path on daemon host<br/>/srv/app-data"] -->|"bind mount: source"| RUN
    VOL["Docker named volume<br/>driver-managed mountpoint"] -->|"volume mount"| RUN
    RUN --> TARGET["Target path in container<br/>/app/data"]
```

### 1.1. One Path Concept, Four Distinct Spaces

| Term | Example | Who uses it? | Key detail |
| --- | --- | --- | --- |
| **Client working directory** | `~/project` when invoking Compose on a laptop | Shell/Compose CLI | May be used to resolve relative paths when building the Compose model |
| **Docker daemon data-root** | `/var/lib/docker` on default rootful Linux | Docker daemon | Where volumes, metadata, and part of image/container data are managed depending on backend |
| **Daemon host bind source** | `/srv/app-data` | Docker daemon host | Actual file/directory attached into the container |
| **Container destination** | `/app/data` | Process inside container | Target in the mount namespace; says nothing about an absolute host path |
| **Volume Mountpoint** | `/var/lib/docker/volumes/demo_data/_data` in a local setup | Docker volume driver/daemon | Metadata pointing to managed storage; not a path for apps to access directly |

Suppose:

```bash
# Illustrative syntax on a Linux daemon where the source has been prepared.
docker run --mount \
  type=bind,source=/srv/app-data,target=/app/data \
  example/app:1.0
```

Here `source=/srv/app-data` is the **daemon host path**, and `target=/app/data` is the **container path**. Image `example/app:1.0` is just a placeholder and need not be run verbatim. If the Docker CLI controls a remote daemon, Docker **does not automatically copy files** from `/srv/app-data` on the laptop to the server.

### 1.2. `localhost`, `pwd`, and `/` Do Not Always Belong to the Same Host

In a Linux container, `/` is the filesystem root **as seen from the process's mount namespace**. It does not automatically equal `/` on the host. Likewise, `127.0.0.1` inside the container is the container's loopback network namespace (unless a different network mode is used).

Running `pwd` **inside the container** shows the container path; running `pwd` **on the host** shows the host working directory. Even if both print `/app`, that **does not prove** they are the same physical directory. You must inspect `docker inspect .Mounts` or mount metadata.

### 1.3. `DockerRootDir` Belongs to the Currently Selected Daemon

```bash
docker context show
docker version
docker info --format '{{.DockerRootDir}}'
```

These commands are for observation; they **do not** modify containers. However, if the context points to a remote daemon, the returned Docker Root Dir belongs to the **remote daemon**. That field is **not necessarily** a directory on the machine running the CLI.

`DockerRootDir` identifies the Docker daemon's root configuration; on newer backends, part of image data resides under a **separate containerd root**. Do not infer "`DockerRootDir=/mnt/docker` ⇒ every image byte is in `/mnt/docker`."

## 2. Where Does Docker Engine Store Data by Default?

Docker Engine has multiple installation models. **There is no single absolute path that applies to every OS, every version, and every daemon context.**

### 2.1. Location Table by Environment

| Environment | Typical default storage location | Additional checks needed |
| --- | --- | --- |
| Linux, **rootful** Docker daemon | `/var/lib/docker` | `data-root`, Docker Engine version, classic storage driver vs. containerd image store |
| Linux, **rootless** Docker daemon | `~/.local/share/docker` | `$XDG_DATA_HOME`, user identity, rootless context, daemon config |
| Windows Server with Windows containers | `C:\\ProgramData\\docker` | Windows daemon config, `windowsfilter` storage driver, Windows path semantics |
| Docker Desktop macOS | Linux engine storage inside a **VM disk image** | Docker Desktop Settings → Resources → Advanced → Disk image location |
| Docker Desktop Windows/WSL2, Hyper-V, or other VMM | Linux engine storage inside the selected backend's disk image/VM | Backend/VMM, disk image location, file sharing, WSL distribution |
| Docker Desktop Linux | Dedicated Docker Desktop VM rather than host Linux `/var/lib/docker` by default | `desktop-linux` context, Docker Desktop disk image |
| Remote Docker context via SSH/TCP | Depends on OS/config of the **remote daemon host** | Do not treat local client locations as the source |

These values are **defaults or common examples**, not a guarantee that a specific installation always uses that path. With Docker Desktop, paths inside the VM do not necessarily appear as browsable host folders. Manage the Docker Desktop disk image using **supported UI/tools**; do not move image files directly while Desktop is running.

### 2.2. Docker `data-root`: What Does the Docker Daemon Manage?

On rootful Linux, the Docker daemon commonly uses `/var/lib/docker` as the **daemon data directory**. It can be customized via `data-root` in the Docker daemon configuration:

```json
{
  "data-root": "/mnt/docker-data"
}
```

**This is an illustrative config snippet, not a command to apply in the lab.** Changing `data-root` on a daemon holding real data requires a backup/migration workflow, filesystem permissions, stopping the daemon, and compatibility checks. **Never edit production `daemon.json` just to see data move.**

`data-root` is not an app environment variable, not a Dockerfile `WORKDIR`, and not top-level `volumes:` in Compose. It is a **daemon option** that generally affects multiple projects on the same Engine.

### 2.3. Docker Engine 29+: The containerd Image Store Creates a Separate Storage Area

Starting with Docker Engine **29.0**, **fresh installations** use the **containerd image store** by default. According to Docker Docs, in a standard rootful Linux environment:

- Docker daemon metadata/volumes/configuration continue to use areas under `/var/lib/docker` unless `data-root` is changed.
- Image contents and container snapshots are managed by containerd, defaulting to **`/var/lib/containerd`** with the corresponding containerd configuration.
- A host **upgraded from an older Docker Engine** may still use the legacy `overlay2` graph driver; you cannot infer the backend solely from the Engine version number.
- Using `userns-remap` has compatibility limitations with the containerd image store per current documentation.

```mermaid
flowchart TB
    ENGINE["Docker Engine on Linux"]
    ENGINE --> ROOT["Docker data-root<br/>/var/lib/docker by default"]
    ENGINE --> MODE{"Image storage backend?"}
    MODE -- "Classic overlay2" --> CLASSIC["Image layers + writable layers<br/>usually in Docker data-root"]
    MODE -- "containerd image store" --> CTRD["Image contents + snapshots<br/>containerd root, e.g. /var/lib/containerd"]
    ROOT --> VOL["Volumes + daemon-managed metadata"]
    ROOT --> LOG["Container metadata and logs<br/>depending on log driver"]
```

**Operational consequence:** `data-root: "/mnt/docker-data"` **does not automatically move** image data stored in the containerd root. If the host's root partition still contains `/var/lib/containerd`, that disk can still fill up even when `/mnt/docker-data` has free space. You must verify the Docker backend and plan any **containerd storage root** configuration separately.

An example containerd configuration from Docker Docs (for conceptual understanding only):

```toml
# /etc/containerd/config.toml — illustrative, DO NOT apply yourself.
version = 2
root = "/mnt/containerd-data"
```

Do not copy this config into a running runtime without guidance for the **exact Docker/containerd version, containerd management mode, downtime, and rollback**. Many environments use containerd managed by packages/systemd or Docker, so configurations and integration points may differ.

### 2.4. Check the Actual Backend Instead of Guessing from Directories

```bash
docker version
docker info --format 'DockerRootDir={{.DockerRootDir}}'
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'LoggingDriver={{.LoggingDriver}}'
```

With the containerd image store, `DriverStatus` may show a value like `driver-type io.containerd.snapshotter.v1`; with a classic storage driver, the output has a different structure. Observe the **actual `docker info`** and consult the matching storage backend documentation; do not rely on finding an `overlay2` directory to confirm the daemon is using it.

### 2.5. Rootless Docker: Docker `data-root` Follows User Identity

Rootless Docker runs the daemon and containers under a non-root user on the host. Per rootless documentation, the data directory is typically `~/.local/share/docker`, daemon configuration is typically in `~/.config/docker`, and the socket is typically at `$XDG_RUNTIME_DIR/docker.sock`. These are **three distinct path types**.

```text
~/.local/share/docker              rootless daemon data directory (default)
~/.config/docker/daemon.json       common daemon config for rootless
$XDG_RUNTIME_DIR/docker.sock       Unix API socket endpoint (not the data dir)
~/.docker/                         Docker CLIENT config/contexts/credentials (not the daemon data dir)
```

Paths may be affected by XDG settings, `data-root`, and contexts. **Not** seeing `/var/run/docker.sock` does not prove Docker does not exist; the CLI may be using a rootless socket or a remote context.

## 3. Types of Data Managed by Docker: Not All Share the Same Lifecycle

To answer "How much disk does Docker use?", classify the objects first. Image layers, container writable layers, logs, named volumes, and build cache have different sharing models, accounting rules, and deletion policies.

| Data type | Who creates and uses it? | Storage location/source per backend | What happens when the container is removed? |
| --- | --- | --- | --- |
| Image manifests/config/content layers | Registry pull, build, Docker Engine | Classic Docker graphdriver or containerd image store | Independent image can remain for other containers to use |
| Container snapshots/writable layer | Container process modifying filesystem outside mounts | Classic storage driver or containerd snapshotter | **Discarded along with the container** |
| Container metadata | Docker daemon: state, mount config, networking, restart policies | Daemon data directory | Container metadata is removed with the container |
| Container stdout/stderr logs | Logging driver, collector | Docker-managed log files, journald, remote logging, or other driver/plugin | Depends on driver/retention; do not treat log files as automatically retained business data |
| Named volumes | Container/service attached to a volume | Volume-driver-managed storage; local volumes usually on daemon host | **Usually retained** until the volume is explicitly removed per policy |
| Anonymous volumes | Image `VOLUME`, `docker run -v /path`, Compose mounts without a source | Volume-driver-managed, Docker-generated name | May remain, but **easily orphaned/hard to reattach** or removed per matching flags |
| Bind mounts | Operator specifies host file/directory | **Outside or inside** `data-root` depending on actual host path | Data at the host source usually persists with its own lifecycle |
| tmpfs mounts | Runtime creates temporary filesystem | Host/VM RAM and memory/swap mechanics per environment | Does not persist when container stops |
| Build cache | BuildKit/buildx storing stages, layers, cache metadata | Backend/builder driver and builder instance | Not necessarily lost when removing an app container |
| Registry data | Container registry server or remote provider | Registry storage, not the client pulling the image | Not directly tied to local containers |

### 3.1. An Image Is Not an Unpacked Application Folder with a Fixed Name

A Docker image has metadata covering its root filesystem, layers, entrypoint, environment, and more. Multiple images share read-only layers; layers may be compressed in the content store and unpacked into snapshot/graph-driver data for containers to use.

```mermaid
flowchart TB
    I1["Image A"] --> BASE["Shared read-only base layers"]
    I2["Image B"] --> BASE
    I1 --> APP1["App A layers"]
    I2 --> APP2["App B layers"]
    BASE --> C1["Container A: writable snapshot"]
    APP1 --> C1
    BASE --> C2["Container B: writable snapshot"]
    APP2 --> C2
```

Because of layer sharing and metadata, you should not sum the `SIZE` column of `docker images` directly as **unique** bytes on disk. There may be shared layers, unpacked snapshots, content blobs, caches, log files, and other metadata.

### 3.2. `docker image inspect` Differs from `docker container inspect`

```bash
# Observation only. Replace with your image/container.
docker image inspect IMAGE_NAME_OR_ID
docker container inspect CONTAINER_NAME_OR_ID
```

Image inspect reports artifact metadata; container inspect provides runtime-specific data such as mounts, networking, state, and (depending on storage backend) graph driver metadata. Neither implies Docker supports manually editing files inside `data-root`.

To view useful metadata fields while avoiding dumping all environment variables:

```bash
docker image inspect IMAGE_NAME_OR_ID \
  --format 'ImageId={{.Id}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Image={{.Image}} State={{.State.Status}}'
```

`IMAGE_NAME_OR_ID` and `CONTAINER_NAME_OR_ID` are placeholders; do not enter them verbatim without real names. Full `docker inspect` output can expose environment values, mount paths, or secrets: review carefully before sharing.

### 3.3. BuildKit Cache Does Not Belong to an App Container's Lifecycle

Docker builds can use BuildKit to store intermediate content, cache metadata, exported caches, and builder state. `docker buildx` supports multiple builder drivers, such as the Docker Engine driver or a builder running in its own container. Thus:

- `docker rm my-app` does not necessarily remove build cache used to build the image.
- `docker image prune` is not the tool for managing **all** BuildKit cache.
- `docker builder du`/`docker buildx du` or corresponding builder commands (depending on CLI/builder) show cache usage; cache cleanup must follow owner and CI policies.
- Cache can be shared across builds and speeds up builds; clearing it indiscriminately can slow pipelines or discard unexported artifacts.
- Having an independent cache does not mean all contents can be trusted blindly: build secrets must use appropriate BuildKit mechanisms rather than baking passwords into layers.

During a disk usage investigation, identify both the **Docker daemon** and the **active builder instance**, avoiding looking solely at `docker system df` and assuming all disk consumption has been measured.

### 3.4. Docker Container Logs Can Consume Disk Outside the Writable Layer

Applications typically write to stdout/stderr; the Docker logging driver captures and stores/forwards logs. With `json-file`, log files are managed by the daemon and are not necessarily counted inside the container's writable layer. By default, `json-file` may **not rotate logs automatically** if unconfigured, leading to host disk pressure.

```bash
docker info --format 'DaemonDefaultLogDriver={{.LoggingDriver}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'ContainerLogDriver={{.HostConfig.LogConfig.Type}}'
docker logs --tail 30 CONTAINER_NAME_OR_ID
```

A logging driver like `local` has its own storage/rotation format; remote drivers follow lifecycle/retention on the destination system. **Do not read, edit, or truncate log files inside Docker's internal directories directly** while the daemon manages them. Adjust logging policy and rotation via supported API/configuration, combined with centralized logging if needed.

An **illustrative** `json-file` policy example, not applied by default:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Values in `log-opts` must be **strings** per Docker daemon config rules. Changing default driver/opts usually takes effect only for **newly created containers** after updating the daemon; existing containers may need controlled recreation to pick up the new settings.

## 4. Container Paths Are Composed from Multiple Filesystem Layers

When running:

```bash
docker exec CONTAINER_NAME_OR_ID ls -la /app/data
```

You see the `/app/data` directory in the **container filesystem view**. However, the bytes may come from:

1. A file in the **image read-only layers**.
2. A file created/modified in the **container writable layer**.
3. A **named/anonymous volume** mounted at `/app/data`.
4. A **bind mount** taken from a daemon host path or a Docker Desktop file share path.
5. A **tmpfs** mount.
6. Another virtual filesystem/mount such as `/proc`, `/sys`, `/dev` provided by the runtime/kernel.

If a mount is attached at `/app/data`, previous image/writable filesystem contents at that path can be **obscured**. You cannot tell by path name alone which layer provides the data.

### 4.1. Layered Filesystem Mental Model

With classic `overlay2`, a simplified model is:

```text
Container sees /
     |
     +-- mounted path /data ------------> named volume / bind / tmpfs
     |
     +-- merged filesystem view
             |
             +-- upperdir: container-specific changes
             +-- lowerdir: multiple read-only image layers
             +-- workdir: OverlayFS helper directory
```

Writing to modify a file that originated in `lowerdir` can trigger a **copy-up** to `upperdir` before the write. When the container is removed, its `upperdir` is discarded while shared image layers can still be used by other containers.

With the **containerd image store**, snapshotters manage content/snapshots instead of just the classic graph driver; the concept of viewing a unified root filesystem remains useful, but **physical directory names and layouts do not necessarily match `/var/lib/docker/overlay2/...`**.

### 4.2. What Changes Does `docker container diff` Show?

Docker provides `docker container diff` to view certain changes in a container's filesystem relative to its image at paths tracked by Docker:

```bash
docker container diff CONTAINER_NAME_OR_ID
```

Symbols can include `A` (added), `C` (changed), `D` (deleted). However, do not treat `diff` as a backup tool or a complete audit method for data in volumes/bind mounts/tmpfs. **Mounted data has its own lifecycle**; do not infer from `diff` that a volume is empty or unmodified.

### 4.3. `docker ps --size` Does Not Measure Total Application Data

```bash
docker ps -a --size
docker system df
docker system df -v
```

`docker ps --size` describes the writable layer/container filesystem size (and certain virtual size information depending on backend); it does **not** fully sum all bytes in named volumes, bind mounts, logging backends, BuildKit builders, and containerd artifacts in every setup.

`docker system df` aggregates categories managed by Docker Engine, with columns like `TOTAL`, `ACTIVE`, `SIZE`, `RECLAIMABLE` depending on CLI version. It is **not the host's `df -h` output** and does not automatically include storage outside the daemon or remote log data.

### 4.4. `docker inspect .GraphDriver.Data` Can Depend on the Backend

On classic `overlay2`, `docker inspect` sometimes displays `GraphDriver.Data.LowerDir`, `UpperDir`, `MergedDir`, `WorkDir`. These values are **implementation details**, not a stable API for applications to read/write data.

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .GraphDriver}}'
```

Do not hard-code `MergedDir` or `UpperDir` in backup scripts. On containerd snapshotters or other backends, these fields may be missing or structured differently. Access data via **mounted container paths or volume APIs/backup tools**, rather than modifying snapshot internals directly.

### 4.5. Linux Kernel Mounts and Files That Look Like They Are in the Image

Paths like `/proc`, `/sys`, `/dev` are usually virtual filesystems/runtime mounts. Files like `/etc/hosts`, `/etc/hostname`, `/etc/resolv.conf` may be managed and mounted into the container by Docker depending on environment. Therefore:

- A file appearing at a familiar path does not prove it was `COPY`ed into the image.
- Editing runtime-managed files may be lost on recreation or overwritten when network config changes.
- Do not use image layers or `docker commit` to store business data/runtime secrets.
- Check mount tables/runtime config before relying on a path as durable storage.

In a distroless image without a shell, you cannot assume `docker exec ... mount` or `ls` will run; `docker inspect` from the host may be more appropriate and avoids installing debug tools into production containers.

## 5. Named Volumes: Data Paths Managed by a Docker Volume Driver

A **Docker volume** is a storage resource managed by Docker via a name/ID and driver. When a container mounts a volume, the application reads/writes the **destination path inside the container**, while the driver handles storage location and lifecycle outside the writable layer.

### 5.1. Configuring a Volume via Docker CLI

**Illustrative** example:

```bash
# On a lab daemon; do not use names belonging to other projects.
docker volume create example_data

docker run --rm \
  --mount type=volume,source=example_data,target=/data \
  busybox:1.36 sh -c 'ls -la /data'
```

`example_data` is the **volume name**. `/data` is the container target. With the `local` driver on default rootful Linux, the volume may have a mountpoint like:

```text
/var/lib/docker/volumes/example_data/_data
```

**This is only a common path pattern.** The driver is not necessarily `local`, the daemon may use a custom `data-root`, Docker Desktop keeps data inside a VM, and storage plugins may use remote/network backends. Applications should never construct `/var/lib/docker/volumes/<name>/_data` strings themselves.

### 5.2. `docker volume inspect` Shows `Mountpoint`, Not the Container Path

```bash
docker volume ls
docker volume inspect example_data
docker volume inspect example_data --format '{{.Mountpoint}}'
docker volume inspect example_data --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

`Mountpoint` is returned by the **daemon/volume driver**. It may be a path on the Linux daemon or a mountpoint managed by a plugin/VM, **not necessarily accessible** from a client laptop or Windows/macOS host.

To find the exact destination inside a container, use `docker container inspect .Mounts` rather than guessing from `Mountpoint`:

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

A volume mount may yield illustrative metadata like:

```json
[
  {
    "Type": "volume",
    "Name": "example_data",
    "Source": "/var/lib/docker/volumes/example_data/_data",
    "Destination": "/data",
    "Driver": "local",
    "Mode": "z",
    "RW": true,
    "Propagation": ""
  }
]
```

**This output is not guaranteed identical on every system.** `Mode`, `Source`, `Driver`, and `Propagation` can differ; the key takeaway is that `Destination=/data` belongs to the container namespace, while `Source`/`Name` describes storage outside the container's writable layer. You should not write or `chmod` `Source` using host commands unnecessarily.

### 5.3. Named Volumes Live Beyond a Single Container's Lifecycle

A container can be removed, its image upgraded, and its container ID changed, yet the named volume **persists if not deleted**. A new container attaching the same volume can see the old data. If it mounts **a different volume**, the application sees different data; Docker does not automatically copy state between two volumes.

Distinguish:

```text
Container A -- /data --> named volume A
Container B -- /data --> named volume A   (same data when permitted)
Container C -- /data --> named volume B   (different data)
```

In Compose:

```yaml
name: reporting_dev

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/app/state

volumes:
  data: {}
```

The volume key `data` is normally prefixed by Compose with the project name, e.g., `reporting_dev_data`. If the operator renames the project to `reporting_ci`, a volume is created/looked up under the new project unless an explicit `name:` or `external` is configured. **Changing the project name does not automatically migrate data.**

### 5.4. Named Volumes Differ from Anonymous Volumes

```bash
# -v /data only requests a volume mount at target /data,
# without providing an explicit source name.
docker run --rm -v /data busybox:1.36 sh -c 'ls -la /data'
```

Docker can create an **anonymous volume** with an auto-generated name/ID for that target. With operations like `docker run --rm`, anonymous volumes attached to the container can be removed depending on lifecycle/flags, whereas named volumes are kept unless explicitly deleted. Compose recreate/down operations also have distinct flags and behavior for anonymous volumes.

**Do not use anonymous volumes as a production backup mechanism** just because old volumes sometimes linger after containers vanish. Give volumes clear names, declare owners/lifecycles, back them up, and inspect them via Docker APIs.

### 5.5. Both Volumes and Bind Mounts Can Obscure Image Data

When mounting an empty volume onto a container directory that already contains files from the image, Docker can **populate image contents into the volume on first mount** under supported conditions (unless `volume-nocopy` is used). Bind mounts typically **obscure image contents** with the host source immediately without any similar population mechanism.

Therefore:

- A new named volume mounted at `/app/default-data` may initially show "default" files from the image.
- Bind-mounting an empty host directory onto the same path can make default files **disappear** from inside the container.
- Subsequent runs with an already-populated named volume **do not mean Docker always overwrites that data** with a new image's defaults.

This is a common cause of "files disappeared after mounting a volume" or "the new image updated defaults, yet the volume still has old data."

### 5.6. A Local Volume Is Not Automatically Backed Up

A `local` Docker named volume is usually tied to **one Docker daemon host/VM**. It does not automatically:

- Replicate to a second host.
- Provide transaction-consistent snapshots for PostgreSQL/MySQL.
- Encrypt at rest with KMS.
- Provide retention/point-in-time restore policies.
- Survive accidental volume deletion, disk failure, or loss of the VM disk image.

For databases or valuable data, use backup tools suited to the application/volume driver and **test restores**, rather than merely confirming `docker volume inspect` succeeds.

## 6. Bind Mounts: `source` Belongs to the Host, `target` Belongs to the Container

With a **bind mount**, Docker maps a specific file/directory on the **Docker daemon host** into a container path. The host source path is chosen by the operator; Docker does not relocate the source into `<data-root>/volumes/...` as it does with named volumes.

### 6.1. Two Syntaxes

```bash
# Explicit form recommended when strict source control is needed:
docker run --mount \
  type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  example/app:1.0

# Short form: host-source:container-target[:options]
docker run \
  -v /srv/myapp/config:/etc/myapp:ro \
  example/app:1.0
```

These commands are **illustrative**; do not run them if the host path does not exist or the image is a placeholder. The `readonly`/`:ro` option restricts write access **through the mount** inside the container; it does not prove the source is encrypted, backed up, or that the Docker daemon API is restricted if the source is a socket.

### 6.2. Absolute Host Paths Differ from Container Paths

Suppose the host has:

```text
Daemon host:
/srv/app/logs/event.log

Container:
/var/log/myapp/event.log
```

When bind-mounting source `/srv/app/logs` to target `/var/log/myapp`, a process inside the container reads `/var/log/myapp/event.log` while the host operator views `/srv/app/logs/event.log`. **Two different paths can point to the same data**, because the mount namespace maps them.

Conversely, if there is no matching mount, `/var/log/myapp/event.log` in the container may reside in the container's writable layer. **Do not search for a file by grepping the exact container path on the host and then assume Docker lost the data.**

### 6.3. Relative Bind Paths and Docker Compose

Compose supports short syntax such as:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

In local Compose, `./site` is a host source resolved according to **Compose project directory rules and the order of `-f` files**. In typical multi-file merges, relative paths use the base directory of the first Compose file, unless supported base-override mechanisms/flags are used.

Command to inspect the model before making changes:

```bash
docker compose -p myproject -f compose.yaml config
```

`config` can show the normalized host source path; that **is not proof** that the host directory contains the right files, has valid permissions, or is usable by a remote daemon.

### 6.4. Remote Daemon: The Source Path Lives on the Daemon Side

```text
Laptop running Docker CLI:
    ~/myproject
    /home/me/data

Remote Linux Docker daemon:
    /srv/app/data

Container on remote daemon:
    /data
```

If the Docker CLI on a laptop requests bind mount `source=/srv/app/data,target=/data`, the source path belongs to the **remote Linux daemon host**. Docker does not automatically sync `/home/me/data` from the laptop to the server.

Docker Desktop is an **exception with built-in file sharing** allowing the Linux VM's containers to mount shared host paths. That mechanism does not prove a standard remote Docker Engine supports transferring bind sources from the client over the network.

### 6.5. Bind Mounts Can Write Directly to the Host

If a bind mount is granted write access, the container process can create/delete/modify files in the host source subject to filesystem permissions. This means:

- Protect mount sources with `readonly` when only read access is needed.
- Never mount the host root filesystem `/`, the Docker socket, home directories containing secrets, or daemon configuration into untrusted applications.
- Never run processes as root or `--privileged` just to bypass host file UID/GID permissions.
- When using SELinux, AppArmor, user namespaces/rootless mode, understand the corresponding mount labeling and ownership rules.
- Bind mount data has no built-in versioning or backup; changes appear immediately on the host.

A bind mount outside Docker's `data-root` is **still** data a container can modify. Therefore, backing up only `/var/lib/docker` can **completely miss** bind-mounted databases and source files placed in `/srv`.

## 7. tmpfs and Virtual Filesystems: Not Every Path Is Stored on Disk

Docker can provide **tmpfs mounts** to Linux containers to place temporary data in host/VM memory. Data on tmpfs **does not persist** after the container stops, even though the path looks like a normal directory.

```bash
# Example only on a LAB daemon; contains no real data.
docker run --rm \
  --tmpfs /scratch \
  busybox:1.36 sh -c \
  'printf "temporary\n" > /scratch/example.txt; cat /scratch/example.txt'
```

The `/scratch` path inside the container is a tmpfs target, **not** `/scratch` on the host and not `/var/lib/docker/scratch`. On Linux, memory/swap/accounting and tmpfs constraints depend on kernel, cgroup/daemon settings; **do not use tmpfs as durable storage for a database**.

### 7.1. Comparing Where Data Comes From

| Container path | Possible data source | Survives container removal? |
| --- | --- | --- |
| `/app/bin/server` | Image read-only layers | The image still has the file, not container writable state |
| `/app/runtime/cache.txt` | Writable layer (if unmounted) | **No**, lost when that container is removed |
| `/data/orders.db` | Named volume mounted at `/data` | **Usually yes**, if the volume is not deleted |
| `/config/app.yaml` | Host bind mount at `/config` | Host file persists independently if not deleted/modified |
| `/scratch/temp.bin` | tmpfs mounted at `/scratch` | **No**, lost when the mount disappears |
| `/proc/self/status` | Virtual procfs | Not application data stored as a file on disk |
| `/run/secrets/token` | Backend-dependent: Compose file source, Swarm tmpfs, secret agent | Depends on backend; do not infer from path name |

### 7.2. A Path Named "secrets" Does Not Prove In-Memory Storage

A Docker Compose secret supplied from a **host file** often goes through a read-only bind mount (in local Linux Compose) and can appear at `/run/secrets/token`. Yet the host source file may still sit on disk. In Docker Swarm on Linux, secret objects use a different management mechanism and in-memory task mount.

Hence **the container path `/run/secrets/...` does not by itself guarantee encryption at rest or in-memory backing**. You must know who provides the mount and the source/storage backend.

### 7.3. A Read-Only Root Filesystem Does Not Alter Volume Lifecycles

A container running with `--read-only` has a read-only root filesystem, yet can still be given writable volumes/tmpfs per configuration:

```bash
# Illustrative runtime pattern for an app supporting a read-only rootfs.
docker run --read-only \
  --mount type=volume,source=app_state,target=/var/lib/app \
  --tmpfs /tmp \
  example/app:1.0
```

`app_state` must exist or be created by Docker in an appropriate environment; the placeholder image cannot be run verbatim. Here a read-only rootfs **does not mean** `/var/lib/app` or `/tmp` are also read-only: mounts have their own permissions. Inspect each mount and its `RW` flag rather than relying on a single container flag.

## 8. Reliable Docker Storage Observation Tools

Instead of digging through and editing files under `/var/lib/docker`, start with the **Docker Engine API/CLI**. The following commands do not delete data, though they may reveal host paths, labels, image IDs, and sensitive metadata.

### 8.1. Identify the Right Docker Daemon

```bash
docker context show
docker context ls
docker version
docker info --format \
  'DockerRootDir={{.DockerRootDir}} StorageDriver={{.Driver}}'
docker info --format \
  'DriverStatus={{json .DriverStatus}}'
```

The Docker CLI can run via SSH/remote contexts; `data-root` results belong to the selected daemon. Do not run data-management Docker commands without checking context/host first, as it is easy to hit production by mistake.

### 8.2. Analyze Space Usage by Object

```bash
docker system df
docker system df -v

# Read-only object listings:
docker image ls
docker ps -a --size
docker volume ls
```

`docker system df -v` often helps identify shared/unique image sizes, container writable sizes, and local volumes per backend capabilities. However, never treat `RECLAIMABLE` as **safe to delete immediately**: stopped containers, images, or volumes may be critical rollback/backup assets.

When Docker Desktop reports a large disk image, `docker system df` can differ from the size seen on the host filesystem due to VM, sparse disk image, internal space, and garbage collection mechanics. Cross-check **Desktop Settings** with metrics inside the backend, and never delete the disk image file directly to "save disk."

### 8.3. Check Which Storage Is Attached to a Container

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.Binds}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.Tmpfs}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .GraphDriver}}'
```

`Mounts` is usually the best source for **effective mounts**, showing `Type`, `Source`, `Destination`, `RW`, `Name`, and `Driver` per type. `.HostConfig.*` fields can help investigate how the container was configured, but **do not always reflect all mounts** when looking at a single field.

**Key point:** `.Mounts[].Destination` is the container path. `.Mounts[].Source` describes the host/driver source per backend. Do not confuse `Source` with a local laptop file path when using a remote context.

### 8.4. Observe Named Volumes via the API

```bash
docker volume ls
docker volume inspect VOLUME_NAME
docker volume inspect VOLUME_NAME \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'
```

With Compose, the actual volume name may include a project prefix or be overridden by top-level `volumes.<key>.name`. For example, a container mounts `/var/lib/postgresql/data`, yet the volume name is `shop_prod_dbdata` and the volume `Mountpoint` is a Docker-managed path. **These three strings are not the same path.**

### 8.5. Observe Files Changed in the Container Writable Layer

```bash
docker container diff CONTAINER_NAME_OR_ID
docker ps -a --size
```

Do not treat `container diff` as a way to see all changes inside volumes/bind mounts. A `/data/report.json` file inside a container might belong to a bind mount; `diff` is not a tool to verify backups of that file.

### 8.6. Check the Logging Backend

```bash
docker info --format '{{.LoggingDriver}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 100 CONTAINER_NAME_OR_ID
```

Do not access Docker daemon-managed log files directly to truncate or edit them. `docker logs` may contain user data/secrets; avoid pasting full contents into public tickets. Under disk pressure, configure logging options, aggregation, and retention per policy.

### 8.7. Docker Desktop: Use Supported Settings and Tools

On Docker Desktop for macOS/Windows/Linux, Linux container storage generally resides in a **VM/backend disk image**, not an exact replica of `/var/lib/docker` on a native host. Under Settings → Resources → Advanced, you can view **Disk image location** and resource limits (UI/options vary by OS/version).

With Docker Desktop, **never move the VM disk image using Finder/Explorer while Desktop is running**. Different versions/VMMs have their own images, and switching backends can hide images/containers/volumes from the old backend even though the data may still sit in the old disk file. Use official workflows to move/backup/restore and always verify the active Docker context.

### 8.8. Distinguish Docker-Managed Paths from OS Disk Usage

Different sources require different measurements:

```text
Docker Engine API:
    docker system df -v

Operating system host:
    filesystem free space/quotas, mount points, disk health

Containerd backend:
    content/snapshotter root, if enabled/configured separately

Docker Desktop:
    VM disk image logical size vs. actual host disk usage

External volumes / bind paths:
    storage driver, NFS/cloud disk, or other host directories
```

No single Docker command measures all of these across every topology. When space runs out, first identify **which filesystem is actually full** before checking which object is consuming it.

## 9. Practice Lab A — Identify the Docker Backend and Paths Without Modifying Data

The goal is to **read metadata** from the current daemon without touching Docker internal files or altering workloads.

### 9.1. Safety Conditions

- Run only against a Docker Engine/daemon you are **authorized to observe**. Before using the Docker CLI, verify whether the context is production/remote.
- Commands apply to modern Docker CLI; output formatting depends on Docker Engine version and backend.
- No `sudo` or host root is needed if the current Docker client is already permitted to connect to the daemon. If you lack access, contact an operator; do not alter socket ACLs yourself.
- Do not run `prune`, `rm`, `mv`, `chown`, `chmod`, or `systemctl restart docker`.

### 9.2. Gather Facts About the Daemon

```bash
docker context show
docker version
docker info --format 'Root={{.DockerRootDir}}'
docker info --format 'StorageDriver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'LogDriver={{.LoggingDriver}}'
```

Record in a table:

| Parameter | Value from actual environment |
| --- | --- |
| Docker context | Fill from `docker context show` |
| Engine version | Fill from `docker version` |
| DockerRootDir | Fill from `docker info` |
| Storage backend | Fill from Driver/DriverStatus |
| Rootful or rootless? | Verify from daemon security options and runtime policy |
| Default logging driver | Fill from `docker info` |
| Containerd image store active? | Conclude only when metadata/backend confirms it |

If `DockerRootDir` differs from `/var/lib/docker`, distinguish whether it is a **custom config**, rootless Docker, Windows backend, or Docker Desktop context. Do not "fix" data back to `/var/lib/docker` just to match the lesson.

### 9.3. Compare Storage Consumption

```bash
docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

Observe at least one example of `Images`, `Containers`, and `Local Volumes` if present. Answer: what belongs to the writable layer? Are logs and external bind mounts fully counted? If `docker system df -v` does not report a category you expected, **that does not prove the category consumes zero disk**.

### 9.4. Present Findings for Lab A

An acceptable report does not need host-sensitive paths or full container metadata:

```text
Context type: local / desktop / remote
Engine backend: classic storage driver / containerd image store / unknown
DockerRootDir: <path redacted if needed>
containerd storage root: <whether verified via backend configuration>
Volume location: managed by volume driver, not inferred from container path
Logging driver: <actual observation>
Conclusion: DockerRootDir and container filesystem target are not in the same namespace.
```

**Do not** treat `sudo ls -R /var/lib/docker` as a required step, as it can expose metadata/credentials and does not reflect the new containerd backend or Docker Desktop VMs.

## 10. Practice Lab B — Four Storage Types, Distinct Lifecycles: Layer, Volume, Bind, tmpfs

This lab runs a BusyBox container **on a dedicated test daemon** to observe four target paths inside the container:

| Container path | Storage type | Expected across `stop/start` of same container | Expected after removing container |
| --- | --- | --- | --- |
| `/layer-only.txt` | Container writable layer | Retained | Lost from new container |
| `/persistent/volume.txt` | Named volume | Retained | Retained if reusing the same named volume |
| `/host/share.txt` | Host bind mount | Retained | Retained on host source if not deleted |
| `/scratch/temp.txt` | tmpfs | Lost after stop/restart | Lost |

### 10.1. Preflight and Preparing a Lab-Only Directory

**Execute only if** the Docker context is a lab daemon, not a production/shared host with other people's data. Use Bash on Linux/WSL with Linux-container Docker Engine; on other hosts/shells, adjust path syntax accordingly.

```bash
docker context show
docker version

# Fixed lab names: run ONLY if they do not already exist.
docker ps -a --filter 'name=^/engine03_lab$'
docker volume ls --filter 'name=^engine03_lab_data$'
```

If a container/volume with the same name already exists, **stop and choose another name**; do not delete someone else's resources. Also verify your working directory is a dedicated lab directory.

From a new directory you own:

```bash
mkdir -p engine03-lab/host-share
cd engine03-lab
```

Confirm `pwd` points to the **newly created lab directory**. With Docker Desktop, this directory must be on a filesystem shared into the Linux VM; with a remote daemon, client-side `$(pwd)` is not always a valid remote host source.

### 10.2. Create a Named Volume and Run the Container

```bash
# Only on a lab daemon where names were verified unused:
docker volume create engine03_lab_data

docker run -d --name engine03_lab \
  --mount type=volume,source=engine03_lab_data,target=/persistent \
  --mount "type=bind,source=$(pwd)/host-share,target=/host" \
  --tmpfs /scratch \
  busybox:1.36 sh -c 'sleep 3600'
```

`--tmpfs /scratch` is for Linux containers. It publishes no network ports, does not mount host root, does not attach the Docker socket, and does not use `--privileged`. The BusyBox container simply sleeps so you can run `docker exec` during the lab.

### 10.3. Create Files in Each Storage Type

```bash
docker exec engine03_lab sh -c '
  printf "from-writable-layer\n" > /layer-only.txt
  printf "from-named-volume\n" > /persistent/volume.txt
  printf "from-host-bind\n" > /host/share.txt
  printf "from-tmpfs\n" > /scratch/temp.txt
'
```

The files contain only **harmless demo strings**. Writing `/host/share.txt` inside the container creates `./host-share/share.txt` on the lab's host source.

Verify using supported tools:

```bash
docker exec engine03_lab sh -c '
  cat /layer-only.txt
  cat /persistent/volume.txt
  cat /host/share.txt
  cat /scratch/temp.txt
'

# On the host inside engine03-lab:
cat ./host-share/share.txt

docker container inspect engine03_lab --format '{{json .Mounts}}'
docker volume inspect engine03_lab_data --format '{{.Mountpoint}}'
docker container diff engine03_lab
```

`docker container diff` can show `/layer-only.txt` added to the container writable layer; it is **not complete evidence** of named volume, bind, or tmpfs contents. In mount inspect, `Destination` values are `/persistent`, `/host`, and `/scratch`. The `Mountpoint` path belongs to the daemon/volume driver, not the `/persistent` path inside the container.

### 10.4. Stop and Restart the **Same Container**

```bash
docker stop engine03_lab
docker start engine03_lab

docker exec engine03_lab sh -c '
  test -f /layer-only.txt && echo "layer: still present"
  test -f /persistent/volume.txt && echo "volume: still present"
  test -f /host/share.txt && echo "bind: still present"
  if test ! -e /scratch/temp.txt; then
    echo "tmpfs: previous file is gone"
  else
    echo "UNEXPECTED: inspect tmpfs setup"
  fi
'
```

Typical result: **writable layer, named volume, and bind retain files**; **tmpfs loses its file** after stop/start. This clarifies that stopping a process is not the same as removing a container, and tmpfs is designed not to persist.

### 10.5. Remove Only the Lab Container; Use a New Container to Read Retained Data

Before removing:

```bash
docker inspect engine03_lab --format 'Name={{.Name}} Image={{.Config.Image}}'
docker container inspect engine03_lab --format '{{json .Mounts}}'
```

Only if name, image, and mounts match the lab:

```bash
docker stop engine03_lab
docker rm engine03_lab

# Create a NEW container reusing the same named volume and lab bind directory:
docker run --rm \
  --mount type=volume,source=engine03_lab_data,target=/persistent \
  --mount "type=bind,source=$(pwd)/host-share,target=/host" \
  --tmpfs /scratch \
  busybox:1.36 sh -c '
    test ! -e /layer-only.txt && echo "old writable layer: gone"
    test -f /persistent/volume.txt && echo "named volume: retained"
    test -f /host/share.txt && echo "bind source: retained"
    test ! -e /scratch/temp.txt && echo "tmpfs: fresh and empty"
  '
```

`docker rm` removes the container and its own writable layer; the **named volume and bind source are not removed** by that command. `docker run --rm` in the second step does not automatically remove a **named volume** referenced by name.

If any expected file is missing, re-check Docker context, volume name, working directory, bind source, and mount metadata before running cleanup; do not use `docker system prune` to "fix" it.

### 10.6. Intentional Cleanup

Resources that may remain after the lab: named volume `engine03_lab_data`, directory `engine03-lab/host-share`, local BusyBox image. **Keeping them for self-inspection is fine.** If you truly want to remove only the lab data, verify with:

```bash
docker volume inspect engine03_lab_data
docker ps -a --filter 'name=^/engine03_lab$'
```

Removal commands are kept **as comments** to prevent accidental copy/execution:

```bash
# Run only after confirming the volume holds only lab data and backups exist if needed:
# docker volume rm engine03_lab_data
#
# Delete ./host-share/share.txt and the engine03-lab directory
# only after confirming 100% it is the directory you just created.
```

Do not use `docker volume prune`, `docker system prune -a --volumes`, or delete directly under `data-root` to clean up on a shared daemon.

## 11. Practice Lab C — Mounts Obscure Image Files Without Deleting Them from the Image

A container path can show different contents after a mount not because the image file was deleted, but because the mount **obscures** the contents built from image layers. This is a common issue when adding a bind mount or named volume at an application path.

### 11.1. Create a Demo Image with Default Data

On a **lab daemon**, in a new test directory `engine03-obscure/` that does not already exist or that you created, prepare a Dockerfile:

```dockerfile
FROM busybox:1.36
RUN mkdir -p /opt/demo \
    && printf "from-image-layer\n" > /opt/demo/origin.txt
CMD ["sh"]
```

Build from that directory:

```bash
docker context show
docker build -t engine03-obscure:lab .
```

Do not put secret files into the build context, and do not build images on a production Docker daemon just for learning. This image only adds a dummy file under `/opt/demo`.

### 11.2. Without a Mount: File from the Image Is Visible

```bash
docker run --rm engine03-obscure:lab sh -c '
  test -f /opt/demo/origin.txt
  cat /opt/demo/origin.txt
'
```

Expected:

```text
from-image-layer
```

This container has no mount at `/opt/demo`, so the file comes from the image layer per the example.

### 11.3. Bind an Empty Host Directory Over the Target

```bash
# Inside the engine03-obscure/ lab directory
mkdir -p ./empty-dir

docker run --rm \
  --mount "type=bind,source=$(pwd)/empty-dir,target=/opt/demo,readonly" \
  engine03-obscure:lab sh -c '
    if test -e /opt/demo/origin.txt; then
      echo "UNEXPECTED: image file still visible"
    else
      echo "EXPECTED: mount obscures image file"
    fi
  '
```

`/opt/demo` is now bound to the **empty host directory** `./empty-dir`; `/opt/demo/origin.txt` from the image is no longer visible at the target path. **No `rm` operation inside the container deleted the file from the image.** Running again **without the mount** shows the image file is still there.

### 11.4. Difference When Using a New Named Volume

A newly created named volume mounted onto an image path containing files can be **populated from the image contents into the volume** by Docker under supported conditions. Do not interpret this behavior as "Docker always overwrites volume data with the image on every `up`."

To observe on a **test** daemon:

```bash
# Only if the volume name does not belong to another project:
docker volume create engine03_obscure_data

docker run --rm \
  --mount type=volume,source=engine03_obscure_data,target=/opt/demo \
  engine03-obscure:lab sh -c '
    test -f /opt/demo/origin.txt &&
    cat /opt/demo/origin.txt
  '
```

The typical result is `from-image-layer`, copied into the **volume initially**. Afterward, the volume follows an independent lifecycle; if a newer image is built with different files, the old volume does not automatically reset to the new image's contents. When you want to prevent population, Docker `--mount` supports mechanisms such as `volume-nocopy` where appropriate.

### 11.5. Conclusions from Lab C

| Test | Where does `origin.txt` come from? |
| --- | --- |
| No mount | Image layer |
| Bind empty host directory at `/opt/demo` | Image file is obscured by the mount, not visible |
| New named volume at `/opt/demo` | May be copied from image into volume initially |
| Existing named volume with data | Volume contents take precedence at the mount target |
| Recreate container without mount | Image file becomes visible again |

**Do not delete production volumes or host files just because an image file is obscured.** The right fix is inspecting mount mappings and storage intent, then recreating the container with the proper configuration.

After the lab, if you wish to remove the demo image/volume, remove only the exact resources **you confirmed you created and no longer need**; destructive commands are commented out:

```bash
# docker volume rm engine03_obscure_data
# docker image rm engine03-obscure:lab
```

## 12. Changing Docker `data-root`: This Is a Daemon Migration Problem

Changing Docker Engine's storage location is not like changing a `DATA_DIR` variable inside a container. `data-root` belongs to the **daemon** and can affect all projects, containers, volumes, and part of image storage on the host. A mistake can make Docker start up like a fresh daemon with an empty store, stopping services or creating unintended empty volumes.

### 12.1. Scenario

A Linux host's `/` partition is running low on space. The operator wants to move Docker-managed data to a dedicated disk at `/mnt/docker-data`.

**Questions to answer first:**

1. Is the Docker daemon rootful or rootless? Which exact Docker context and host?
2. What does `docker info` report as the current `DockerRootDir`?
3. Is it using **classic `overlay2`** or the **containerd image store/snapshotter**?
4. Does a fresh Docker Engine 29 install have image data under `/var/lib/containerd`?
5. Which named volumes hold databases/critical state? Have backups/restores been tested?
6. Are there bind mounts **outside `DockerRootDir`** in `/srv`, `/mnt`, NFS, or host directories?
7. Does the new filesystem have adequate capacity, inodes, permissions, SELinux labels, overlay/snapshotter support, and I/O durability?
8. Are there a maintenance window, rollback plan, and post-migration verification plan?

### 12.2. Why Editing `daemon.json` Alone Is Not Enough

If you change the config to:

```json
{
  "data-root": "/mnt/docker-data"
}
```

while old data remains in `/var/lib/docker`, after a restart the Docker daemon may **not see the containers/volumes from the old `data-root`** and will initialize a fresh directory structure at the destination. Old data is not necessarily deleted, yet from the Docker CLI it can look as if "all containers disappeared."

With the containerd image store, images/snapshots in the **containerd root** also require separate migration/configuration; changing Docker `data-root` **does not change** containerd `root`. A migration plan that moves only half the backend can leave the root partition full.

### 12.3. Conceptual Runbook — Do Not Run Directly in Production

This is a **technical sequence**, not a verbatim script; exact commands and steps depend on OS, systemd units, containerd integration, backend, and storage driver:

1. **Inventory**: Confirm Docker context, Engine version, storage backend, current `data-root`, containerd root, and all external source mounts.
2. **Capacity/quota**: Measure used space and growth; check inodes, filesystem type, rootless permissions/SELinux, and mounts.
3. **Backup**: Back up app/database data using consistent mechanisms, platform-appropriate snapshots/backups, and test restoring in another environment.
4. **Freeze operations**: Agree on a maintenance window, stop deployment jobs, pause writes, stop workloads in dependency order, and ensure data is flushed.
5. **Stop daemon/backend in the right order**: Identify Docker/containerd services and mounts to detach; never copy while active writes lack snapshot consistency.
6. **Copy/migrate data via an official procedure**: Preserve ownership, xattrs, hardlinks, symlinks, ACLs, and SELinux contexts; storage backends may require specific steps—do not copy snapshot directories casually.
7. **Update daemon and containerd configs** per the verified backend; check CLI/systemd flags to avoid duplicate/conflicting `data-root` declarations.
8. **Controlled start**: Verify daemon health, `DockerRootDir`/`DriverStatus`, and that containers/networks/volumes reappear with the right IDs/names/mountpoints.
9. **Functional validation**: Test app/DB connections, read/write checks, healthchecks, logs, backup jobs, scheduled tasks, and CI builds.
10. **Rollback plan**: Commit to the switch only after data verification; retain the old copy until policy allows cleanup.

**There is no single `mv /var/lib/docker ...` command that is universally safe across all versions/backends.** Do not put `rsync`/`cp`/`mv` into practice without verifying the storage driver and daemon state. A "raw" copy while a database is running can produce corrupted recovery data.

### 12.4. Two Daemons Must Never Share a `data-root`

Docker Docs warn that **each daemon needs its own dedicated data directory**. Pointing two daemons at the same directory over NFS/shared filesystem is not a valid HA setup and can cause undefined errors or metadata corruption. Use proper networking/storage drivers/cluster orchestration when multiple hosts are needed; never point two daemons to the same `data-root`.

### 12.5. Switching Storage Backends Can "Hide" Images/Containers

Docker Docs note that switching between the legacy graphdriver and the containerd image store can make images/containers from the previous backend **temporarily invisible under the new backend** even though the data on disk has not been deleted. This is distinct from changing `data-root` yet produces a similar "Docker lost my data" symptom.

Therefore, record explicitly:

```text
Before change: Docker version + DriverStatus + DockerRootDir
After change:  Docker version + DriverStatus + DockerRootDir
```

Do not delete directories assumed to be "old and unused" before understanding backend switches, backups, and migration paths. Some data may still be needed for rollback.

## 13. Backup and Recovery: Know Which Layer the Data Belongs To

**"Backing up Docker" does not mean compressing all of `/var/lib/docker`.** There are different data types with different recovery methods, and Docker Desktop/containerd may store data elsewhere.

### 13.1. Backup Responsibility Map

| Object | Typically appropriate approach | What is easily missed |
| --- | --- | --- |
| Built and published images | Registry with access control and retention; store digests/provenance, optionally `docker image save` for offline copies per workflow | Build secrets should not be in images; cache/build context differ from the artifact |
| Application config | GitOps/source control, encrypted backups for sensitive configs | Local env/secrets not committed and requiring separate provisioning |
| Database on named volume | DB-native logical/physical backups, WAL/PITR, restore tests | Volume existing does not mean a consistent backup |
| Bind-mounted host data | Host/filesystem backups with ACL permissions and application consistency | Source sits outside Docker `data-root` |
| Container writable layer | Generally treated as **ephemeral**; avoid storing business state here | Important files accidentally written into the layer by apps |
| Docker/Compose metadata | Infrastructure-as-code, manifests, container/image/volume inventories | Runtime secrets, daemon settings, and environment context |
| Docker Desktop VM/disk image | Official backup workflow while Desktop is stopped, or per-workload data export | Sparse disk images, backend-specific data, and VM state |
| External volume/plugin | Backups per storage backend/cloud provider | Local `docker volume inspect` does not hold all data |
| Logs | Centralized logging/retention per policy | Local log files should not be manually edited to "back up" |

### 13.2. `docker save`, `docker export`, and `docker cp` Do Not Replace Volume Backups

```text
docker image save     → serialize image layers/metadata to save and reload images
docker export         → export container filesystem view per CLI semantics
docker cp             → copy files between container and client filesystem
docker volume inspect → view volume metadata; DOES NOT back up bytes
```

In particular, `docker export` **does not export the contents of mounted volumes** as a complete data volume backup; underlying directory/image contents may be exported instead of mount contents. `docker commit` also **excludes data inside mounted volumes** and is unsuitable as a database backup.

`docker cp` is useful for copying permitted files from a container, but **does not automatically guarantee snapshot/transaction consistency** if an application/database is actively mutating data. None of these tools provide database point-in-time recovery.

### 13.3. Database Data Volumes: Backups Must Be Application-Aware

For PostgreSQL:

- `pg_dump`/`pg_restore` suit logical backups within supported databases/objects.
- `pg_basebackup` and WAL archiving/PITR support physical backup/point-in-time recovery requirements.
- Storage snapshots must coordinate with the database and recovery workflow to ensure crash/transaction consistency.

For MySQL, Redis, Elasticsearch, or other systems, **do not apply PostgreSQL backup commands mechanically**; use their respective tools and consistency contracts. A volume's purpose is **moving state out of the writable layer**, while backup/restore has its own independent lifecycle.

### 13.4. What Must a Backup Verification Test Answer?

1. Have you verified **which volume/bind source** and **which daemon/VM** actually holds the data?
2. At **what point in time** was the backup taken, and is it consistent with transaction/app requirements?
3. Is the backup stored in a **different fault domain** from the host holding Docker `data-root`?
4. Are encryption at rest/in transit and proper IAM applied to backup files?
5. Can it be restored into an **isolated environment** with a compatible image/DB version?
6. Have you verified the restored data and app permissions, rather than merely checking that the backup file is non-empty?
7. Are RPO/RTO measured via restore rehearsals?
8. When changing `data-root`/containerd backend, do backups cover both volumes and data sources outside Docker root?

A team that saves only `compose.yaml` can recreate containers yet **will not automatically have business data**. A team that saves only a VM disk image may recover storage yet lack source code, registry credentials, or secret manager keys needed to operate. You need a **layered backup strategy**.

### 13.5. Restoring to a New Host Requires More Than Reattaching the Old Path

When moving a Docker workload to a new daemon:

- Images must exist in the registry or be imported for the right platform.
- Compose project name and named volume identities must be aligned consistently.
- Bind mounts need **source paths that actually exist on the new daemon**.
- Volume data must be restored into the right storage backend/mountpoint via a supported method.
- UID/GID, file permissions, SELinux, encryption keys, and secrets must be compatible.
- Database image major version/`PGDATA` path must match the data format.
- Networks, published ports, TLS, DNS, firewalls, and dependency endpoints must be updated.

**Do not** assume that having `/var/lib/docker/volumes/mydb/_data` on two hosts means the data is synchronized; they can be **two completely independent volumes**.

## 14. Capacity Management: Which Disk Is Full and Why?

A `no space left on device` incident can occur even when `docker system df` reports modest usage—due to `data-root` vs. containerd root differences, host bind paths, logs, filesystem quotas, inodes, or Docker Desktop VM disk limits.

### 14.1. Distinguishing Types of Resource Exhaustion

| Symptom | Cause to check | Tool/evidence source |
| --- | --- | --- |
| Docker pull/build fails because `/` is full | containerd image store still uses root partition | Docker version/`DriverStatus`, containerd root config, OS disk |
| Container fails writing `/tmp` | Writable layer/quota/tmpfs size/inodes | `.Mounts`, resource limits, host/VM filesystem |
| PostgreSQL reports disk full | Named volume or bind source filesystem is full | Mount mapping, host storage metrics, DB logs |
| `docker system df` shows large images | Images/build cache/stopped containers | `docker system df -v`, builder usage |
| Daemon logs grow endlessly | Unrotated `json-file` or excessive app logging | `LoggingDriver`, `LogConfig`, centralized logging |
| Docker Desktop reports large disk image | VM disk image/limit, backend-specific image storage | Docker Desktop Settings → Resources → Advanced |
| Cannot create files despite free `df -h` | Inodes exhausted, quota/user permissions/read-only mount | OS inodes/quotas, container mounts, error details |
| Volume `Mountpoint` inaccessible from laptop | Volume resides on remote daemon or VM | `docker context`, volume driver/host |
| Host disk usage does not drop after image cleanup | Shared layers, VM sparse image, BuildKit cache, or open file descriptors | Docker/host metrics and backend-aware tools |

### 14.2. Read Metrics Before Deleting

```bash
docker context show
docker info --format \
  'DockerRootDir={{.DockerRootDir}} DriverStatus={{json .DriverStatus}}'

docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

If managing a native Linux Docker daemon, also check **host filesystem free space and inodes** using operator-approved OS tools. However, with remote contexts or Desktop, OS commands run on your laptop **do not reflect** the disk holding daemon data.

### 14.3. `RECLAIMABLE` Does Not Mean Safe to Delete Immediately

An image unattached to current containers may be an artifact needed for rollback. A volume with no running container may still hold database backups, migration data, or state for a scheduled stopped service. Build cache may be a shared CI accelerator used across teams.

**Before cleanup, classify:**

1. Who owns the resource? Are there labels/project/release records?
2. Does it hold business data/secrets/rollback artifacts?
3. Is the resource truly unreferenced, or is the workload merely stopped?
4. Do verified backups and restore rehearsals exist?
5. How much free space is expected to be reclaimed, and what is the pipeline impact afterward?
6. Does cleanup require change approval/a maintenance window?

Commands like `docker system prune`, `docker image prune`, `docker volume prune`, and `docker builder prune` **delete data/resources** depending on options and backend. Never put them into a default "fix disk full" script without inventorying scope. `--volumes`, `-a`, and other flags change deletion scope; read the matching help/docs before running.

### 14.4. Never Manually Delete Files Under `/var/lib/docker` or `/var/lib/containerd`

A common mistake:

```text
See /var/lib/docker/overlay2 or /var/lib/containerd is huge
  → enter directory as root
  → delete a few "old-looking" directories
  → Docker metadata/refs, image layers, or snapshots break
```

**Never use this approach to free space.** These directories are managed by Docker Engine/containerd/storage drivers; reference counts, snapshot relationships, metadata, and open file handles are not visible from directory names. Use Docker CLI/storage APIs per policy with proper backups.

### 14.5. Measures to Prevent Disk Pressure

- Allocate appropriate disk capacity/partitions for both Docker `data-root` **and** containerd root if the backend uses a separate area.
- Configure log rotation/retention properly and collect centralized logs.
- Apply quotas/resource limits on volumes/filesystems where supported, with alerts before exhaustion.
- Maintain a CI-appropriate build cache policy and prune conditionally after inventorying references.
- Track image growth, shared layers, container writable layers, and stopped container counts.
- Separate database/stateful volumes from small root partitions, with backups and I/O monitoring.
- Establish lifecycle policies for dev/CI/ephemeral resources; apply labels/ownership before cleanup.
- On Docker Desktop, monitor disk image location, disk limits, and the active VMM backend.
- Alert on **disk bytes, inode usage, read-only filesystem states, storage latency**, and application error rates.

## 15. Security and Access Control When Working with Docker Storage

Knowing where `data-root` lives is essential for observation and backup, yet **it does not mean every application or user needs direct access to that directory**. Docker Engine manages data for many containers and projects under the same daemon, potentially including secrets, databases, logs, and network metadata.

### 15.1. The Docker API and Host Storage Carry High Privileges

On a **rootful Docker Engine**, anyone with full Docker API access (via the Docker socket or remote credentials) can perform host mount and workload operations unavailable to an ordinary container. Therefore:

- Never mount `/var/run/docker.sock` into an Internet-facing app just to read container status.
- Never run `--privileged` containers or mount `/var/lib/docker` into an app container to "inspect Docker data."
- Never grant read/write access to the entire daemon data directory to a non-root process handling untrusted input.
- Never use `chmod -R 777 /var/lib/docker` or `/var/lib/containerd` to bypass permission errors.
- Never copy raw container metadata/log files to uncontrolled locations, as they may expose credentials, mount paths, tokens, or internal details.

When storage visibility is needed, prefer **authorized Docker CLI/API access**, exporters, or trusted operational services rather than exposing raw host filesystems to business containers.

### 15.2. Container Paths Are Not a Strong Enough Authorization Boundary

An app inside a container sees `/data`. If `/data` is a read-write bind mount to `/srv/prod-db`, it can modify the host source directly per filesystem permissions. If `/data` is a named volume shared across services, multiple processes can mutate the same data.

Evaluate by:

```text
Who runs the process in the container?  UID/GID, capabilities, user namespaces
What mounts does the container have?     type, source, target, RW, propagation
Who is the storage owner/driver?         local, remote, external, rootless, Desktop
How sensitive is the data?               credentials, database, logs, keys
What are the access boundaries?          filesystem permissions, SELinux/AppArmor, IAM
How are backups and audits handled?      versioning, access logs, encrypted backups
```

Container rootfs `read_only: true` **does not automatically make named volumes or bind mounts read-only**. Conversely, `readonly` on a mount can block application writes even if the underlying image layer had traditional write permissions.

### 15.3. `:ro` on a Mount Source Does Not Make the Docker Socket Safe

For data files, `:ro` reduces write risks through a bind mount. However, if the bind source is the **Docker Engine Unix socket**, permission to connect to the socket allows a process to make API calls altering daemon state; **a read-only mount does not make the API read-only**.

Never evaluate a mount solely from `RW=false`; check **whether the source is a regular file, directory, socket, or privileged resource**.

### 15.4. UID/GID, Rootless, and User Namespaces

Files on bind mounts obey host Unix owner/group/permissions per user namespace mapping. UID 1000 inside a container is **not always** UID 1000 on the host when userns remap or rootless mapping is active. Named volumes also require ownership matching the runtime image/user.

When encountering `Permission denied`:

1. Confirm the exact daemon/host source, mount type, and `RW`.
2. Confirm the application's runtime UID/GID and the data source's owner/mode.
3. Check SELinux/AppArmor, rootless/userns, and filesystem ACLs.
4. Apply appropriate `chown`/ACL/labeling **only on the specific resource with a clear owner**, following change control.
5. Never `chown` all of Docker's internal directories or disable SELinux just to fix one mount.

### 15.5. Never Put Secrets into Image Layers or Container Logs

A secret `COPY`ed into an image can remain in pushed layers/history/caches in the registry. Deleting the file in a later layer **does not guarantee** the secret disappears from image history. An app logging secrets to stdout/stderr can cause the logging driver to persist plaintext inside host-managed logs.

Prefer BuildKit secret mounts at build time, secret managers, or policy-compliant runtime secret delivery, along with image scanning, log redaction, and rotation. **Docker Root Dir is a privileged storage area**; backups of it may contain sensitive data requiring encryption and access control.

## 16. Diagnosing Paths and Storage Without Destroying Data

When a path or storage issue appears, check at the **right layer**: client/context → daemon/backend → mount mapping → app permissions/lifecycle.

### 16.1. Common Symptoms Table

| Symptom | Possible cause | Non-destructive check |
| --- | --- | --- |
| `/var/lib/docker` not found on laptop | CLI targets Desktop VM or remote daemon; rootless `data-root` differs | `docker context show`, `docker info .DockerRootDir` |
| `DockerRootDir` is `/mnt/docker`, yet `/` is still full | containerd image store still uses `/var/lib/containerd`, or logs/other OS data | `DriverStatus`, host disk usage, containerd config |
| `/var/lib/docker/overlay2` folder visible, yet images missing | Backend switched, orphaned data, or different driver | Docker Engine version, `DriverStatus`, before/after switch records |
| Images "disappeared" after Docker Engine upgrade | Classic graphdriver ↔ containerd image store switch | Check backend configuration; do not delete old data |
| `docker ps --size` is small, yet Docker host is nearly full | Named volumes, logs, caches, image content, bind sources, or containerd root | `docker system df -v`, logging driver, host FS |
| `docker system df` reports reclaimable, yet volume is a critical DB | Data still needed for rollback/backup despite no container referencing it | `volume inspect`, owner/labels, restore plan |
| File visible in container, not found at same path on host | Container path is in image/writable layer or another mount target | `docker inspect .Mounts`, backend/volume inspection |
| App file "disappeared" after adding bind mount | Mount obscured pre-existing image file | Compare container run with/without mount using a lab image |
| `/app/data` empty after Compose redeploy | Project name changed; different volume name; wrong target/source | `compose config`, `volume ls/inspect`, `.Mounts` |
| `docker volume inspect` returns Mountpoint missing on macOS | Volume resides inside Docker Desktop Linux VM | Docker Desktop Settings/backend/context |
| `--mount type=bind` reports source does not exist | Wrong host path or source sits on client of a remote daemon | Daemon host path, context, Docker Desktop sharing |
| `-v source:target` unexpectedly creates a directory | Short bind syntax auto-creates missing host paths | Inspect host path; use `--mount`/long syntax to fail clearly |
| `not a directory` / file bind fails | Source is a directory while target is a file, or vice versa | `Source`/`Destination`, file types, actual paths |
| `permission denied` writing to mount | Read-only mount, UID/GID, SELinux/userns, ACL | `.Mounts.RW`, runtime user, host source ownership |
| `no space left on device` in PostgreSQL volume | Underlying backend filesystem/quota holding data dir is full | DB logs, volume source driver, host storage metrics |
| `/scratch` file disappears after restart | `tmpfs` is non-persistent | `.Mounts` and tmpfs type |
| `/run/secrets` exists, yet file is plaintext on host | Compose file secret uses a host bind source | Secret backend and filesystem encryption |
| `docker logs` large, yet `docker ps --size` small | Logs reside outside writable layer under logging driver management | Logging driver/`LogConfig`, retention |
| Container fails to start after changing `data-root` | Incomplete migration, permissions/SELinux, containerd root, or config conflict | System/daemon logs, backend config, rollback plan |
| New Windows Docker Desktop backend lacks old volumes | Separate VMM/WSL/Hyper-V disk images | Docker Desktop VMM settings, backup/restore |
| Named volume missing after `down` | Command used `-v`, external volume, different project, or `prune` | Volume inventory/backup records; perform no further cleanup |
| Data in writable layer gone after recreate | Writable layer is tied to the removed container | `docker container diff`, image/volume design |

### 16.2. Diagnostic Flowchart

```mermaid
flowchart TD
    A["Data missing / disk full / path error"] --> B["Docker context: which daemon?"]
    B --> C["Docker info: DockerRootDir + DriverStatus"]
    C --> D{"Is target data<br/>inside a mount?"}
    D -- "Yes" --> E["inspect .Mounts: Type,<br/>Source, Destination, RW"]
    E --> F{"Volume / bind / tmpfs?"}
    F -- "Volume" --> V["volume inspect, driver,<br/>name, owner, backup"]
    F -- "Bind" --> H["Check source on daemon host,<br/>permissions and file sharing"]
    F -- "tmpfs" --> T["Temporary data, non-persistent"]
    D -- "No" --> G["Image/snapshot/writable layer<br/>or virtual filesystem"]
    G --> I["container diff, ps --size,<br/>image/backend metadata"]
    V --> J["Check owner + lifecycle<br/>before any modification"]
    H --> J
    T --> J
    I --> J
    J --> K["Backup/rollback if needed,<br/>fix via supported API/config"]
```

### 16.3. Lowest-Risk Workflow

```bash
# 1) Right daemon?
docker context show
docker version
docker info --format \
  'Root={{.DockerRootDir}} DriverStatus={{json .DriverStatus}}'

# 2) Usage and objects?
docker system df -v
docker ps -a --size
docker volume ls

# 3) Right container holding the target path?
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
docker container diff CONTAINER_NAME_OR_ID

# 4) If Mount Type=volume, inspect the resource named in .Mounts.
docker volume inspect VOLUME_NAME
```

These are **read-only** illustrative commands with placeholders. If you need to inspect inside a running container, `docker exec` can be used when the image includes tools; however, an exec command can still modify data if it performs writes, so run only approved read commands.

### 16.4. Four Questions to Answer Before Concluding "Docker Lost Data"

1. Is the current Docker daemon/context **the same daemon that previously held the data**?
2. Does the container/service still use the **exact same named volume/bind source** and `Destination`?
3. Was the previous data in a **deleted writable layer**, `tmpfs`, or durable storage?
4. Was there a change in **classic/containerd backend, Docker Desktop VMM, project name, `data-root`, or image version/`PGDATA` path**?

If these four questions remain unanswered, do not overwrite with a restore or run `prune`. A "freshly initialized" container does not prove old data was erased from disk; it may simply be looking at **a different storage area**.

## 17. Operational Scenarios: Same "File Path," Different Root Causes

### 17.1. Scenario A — Docker `data-root` Changed, Yet `/` Partition Keeps Filling Up

**Context:** A Linux machine with a fresh Docker Engine 29 installation has the Docker daemon `data-root` set to `/mnt/docker-data`. A week later, new builds/pulls still fill the `/` filesystem.

**Do not conclude:** "Docker ignored `data-root`," or delete `/var/lib/containerd` directly.

**Verify:**

1. Are Docker context/daemon pointing to the right host?
2. Is `docker info .DockerRootDir` actually `/mnt/docker-data`?
3. Does `DriverStatus` indicate the containerd snapshotter?
4. What is the current containerd storage root configuration? Is it still at `/var/lib/containerd` on the root filesystem?
5. Does OS disk/inode/BuildKit/logging usage match the symptom?

**Conditional conclusion:** Docker `data-root` and containerd root are related settings but **not identical** when using the containerd image store. Migration/containerd configuration requires its own runbook, never `rm -rf`.

### 17.2. Scenario B — Compose Redeploy Leaves Database "Empty"

**Context:**

```text
Previous deployment:
    project = shop_prod
    volume  = shop_prod_dbdata
    target  = /var/lib/postgresql/data

New deployment:
    project = shop_production
    volume  = shop_production_dbdata
    target  = /var/lib/postgresql/data
```

The container destination `/var/lib/postgresql/data` **did not change at all**, yet the mount `Source` is a **different volume** because the project name changed. PostgreSQL may initialize a brand-new database inside the empty volume.

**Safe investigation:**

```bash
docker compose ls --all
docker volume ls --filter label=com.docker.compose.project=shop_prod
docker volume ls --filter label=com.docker.compose.project=shop_production
```

Then inspect the volumes/mounts and verify database identity using trusted DB tools. **Do not delete either volume**, and do not overwrite with a restore before confirming the original data source. Container path names do not reveal volume identity.

### 17.3. Scenario C — Developer Looks for `/var/lib/docker/volumes` on macOS

**Context:** A developer using Docker Desktop on Mac runs `docker volume inspect`, sees a Linux `Mountpoint` path, and cannot find it in Finder.

**Plausible cause:** The Docker Linux Engine runs inside a VM, and Docker-managed storage resides inside a **VM disk image**. `Mountpoint` is meaningful to the daemon/VM, **not a Finder directory on macOS**.

**Right approach:** Use `docker volume inspect`, container mounts, `docker cp`, or appropriate backup tools; check Docker Desktop Settings for disk image location/limits. Do not create a matching folder on Mac expecting Docker to move data there; do not move/delete the VM disk image casually.

### 17.4. Scenario D — Binding an Empty Directory Makes Image Files Disappear

**Context:** An image contains `/etc/myapp/default.yaml`, and the container runs fine without mounts. After adding `- ./config:/etc/myapp:ro`, the app reports the file is missing.

**Plausible cause:** Host `./config` is empty or points to the wrong path, obscuring the image's entire `/etc/myapp` directory. The image file still exists in the layers, just hidden at the mount target.

**Right approach:** Check effective Compose config/path and host source contents, then mount at the right subpath or provide the needed files. Avoid assuming the app image was built wrong or trying to edit image layers.

### 17.5. Scenario E — API Writes `/data/report.csv`, Removing Container Loses File

**Context:** An API writes reports to `/data/report.csv`, yet the Compose file **has no mount** at `/data`. CI deploys a new version, recreates the container, and the reports are gone.

**Cause:** The data lived in the **container writable layer** and was discarded when the container was removed. Docker did not "ignore `data-root`"; that is the designed lifecycle of the writable layer.

**Fix:** Move valuable state to a named volume, managed bind path, or object storage. Back up/migrate existing data before removing the container holding that state. Once a file is lost with a container and no backup exists, no general Docker API command can restore it.

### 17.6. Scenario F — Disk Usage Grows While `docker images` Looks Small

**Context:** `docker ps --size` shows a few MB in writable layers and `docker image ls` shows no giant images, yet the filesystem hosting Docker data is nearly full.

**Additional areas to check:**

- Named/anonymous volumes, especially databases and user uploads.
- Container stdout/stderr logs per the logging driver.
- BuildKit/buildx caches and builder instances.
- Containerd content/snapshot root on newer backends.
- Host bind paths residing on the same filesystem.
- Deleted files still held open by processes, filesystem snapshots, inodes, and non-Docker OS data.

**Right approach:** Combine `docker system df -v` with logging/config/host storage metrics and classify owners before cleaning up. Do not rely solely on image size or container writable size.

### 17.7. Scenario G — Rootless Docker "Loses Containers" After Changing User/Context

**Context:** An operator logs in as another user or switches the Docker context from rootless to rootful and sees an empty list of containers/volumes.

**Likely cause:** The two daemons use **different data directories/socket endpoints**, managing two independent sets of Docker objects. User A's `~/.local/share/docker` is not the rootful daemon's `/var/lib/docker` or user B's `data-root`.

**Investigation:** Check user, context, `DockerRootDir`, rootless `SecurityOptions`, and before/after endpoints. Do not copy/`chown` rootless directories between users as root without a supported migration runbook.

### 17.8. Common Takeaways

| Failure pattern | Frequently overlooked variable |
| --- | --- |
| "Data disappeared" | Container lifecycle, volume name, project name, backend/context |
| "Docker is in the wrong folder" | Rootful/rootless/Desktop/remote, `data-root` vs. containerd root |
| "Image file disappeared" | Bind/volume mount obscuring |
| "Host disk full" | Logs, caches, volumes, containerd root, bind paths/inodes |
| "Permission denied" | Source owner/ACL, runtime UID/GID, read-only, SELinux/userns |
| "Backup won't restore" | Inconsistency, backend/major version/keys/host mismatch |

The most important habit: **inspect data ownership and mount mappings before changing anything**. A single path is never enough to diagnose the root cause.

## 18. Exercises and Self-Check

### Exercise A — Reading All Three Paths Accurately

Suppose a container has `.Mounts`:

```json
[
  {
    "Type": "bind",
    "Source": "/srv/team-a/config",
    "Destination": "/etc/service",
    "RW": false
  },
  {
    "Type": "volume",
    "Name": "team_a_dbdata",
    "Source": "/var/lib/docker/volumes/team_a_dbdata/_data",
    "Destination": "/var/lib/postgresql/data",
    "RW": true
  }
]
```

This is **illustrative metadata** for a local Linux volume driver, not guaranteed output on every backend. Answer:

1. Which host does `/srv/team-a/config` reside on when the Docker context is remote?
2. Which filesystem view do `/etc/service` and `/var/lib/postgresql/data` belong to?
3. What does `RW=false` state, and what does it **not** state about encryption/backups?
4. Why should the application not open `/var/lib/docker/volumes/team_a_dbdata/_data` directly?
5. If the volume driver is remote or Docker Desktop, is `Source` still directly accessible on your laptop?

**Hint:** Start with **daemon identity**, then read `Type`, `Source`, `Destination`, `RW`.

### Exercise B — Distinguishing `data-root` and Containerd Root

A freshly installed Linux Docker Engine 29 reports:

```text
DockerRootDir=/mnt/docker-data
DriverStatus=[[driver-type io.containerd.snapshotter.v1]]
```

The host has two filesystems:

```text
/mnt/docker-data  plenty of free space
/                 nearly full
```

Explain why Docker can still fill `/` when pulling/building images and which parameters to inspect. Propose a **non-destructive plan** to adjust the containerd root per documentation and maintenance window.

**Hint:** `data-root` does not automatically relocate image/snapshot data of the containerd image store.

### Exercise C — Predicting the Lifecycle of Four Files

A lab container contains:

```text
/layer/a.txt    writable layer
/volume/b.txt   named volume
/host/c.txt     bind host directory
/tmpfs/d.txt    tmpfs
```

Build a matrix for:

1. `docker restart` on the same container.
2. `docker stop` then `docker start` on the same container.
3. `docker rm` then creating a **new container** with the same image and no volume attached.
4. `docker rm` then creating a new container **reattaching the same volume and bind source**.
5. Deleting the named volume after confirming it is no longer used.

**Hint:** Writable layer is tied to the container, volume to the storage resource, bind to the host source, and tmpfs is temporary only.

### Exercise D — Image File Obscured

An image contains `/app/config/default.json`. An operator bind-mounts an empty host `./config` onto `/app/config` and starts the app; the file is no longer visible.

Explain:

- Was the image file deleted from the layer?
- Where must new files appear if keeping the bind mount?
- If removing the bind mount and recreating the container, what changes?
- What population behavior does a new named volume mounted at the same target have, and what are its limits?

### Exercise E — Confusing Client Host with Daemon Host

A developer has `/Users/dev/app-data` on a laptop, with a Docker context pointing to a Linux server. The developer runs a command requesting bind source `/Users/dev/app-data`, target `/data`.

Why may the remote Docker daemon report that the source does not exist? Does `docker compose config` succeeding prove the mount source is valid on the remote host? Suggest appropriate solutions such as provisioning the source on the daemon, controlled data transfer, registry/object storage, or a managed shared storage mechanism.

### Exercise F — Why `docker ps --size` Does Not Match `df -h`

A container has a writable size of 2 MiB, yet the Docker host uses 200 GiB:

- 150 GiB database in a named volume.
- 20 GiB stdout/stderr logs.
- 20 GiB build cache.
- 10 GiB image/snapshot data or other metadata.

Explain how each category sits outside that 2 MiB number. Which Docker/OS commands help observe each, and why should you never run `rm -rf /var/lib/docker/...`?

### Exercise G — Docker Desktop and VM Disk Image

A macOS user runs `docker volume inspect cachedata` and sees `Mountpoint=/var/lib/docker/volumes/cachedata/_data`, yet Finder does not have that path.

Explain the VM layer and disk image, how data is viewed by the container, where to inspect Disk image location, and why you must not move the disk image while Docker Desktop is running. Distinguish a host directory used as a **bind mount** from a **named volume** directory inside the Linux VM.

### Exercise H — Rootless, Docker Client Config, and Daemon Data

Distinguish:

```text
~/.docker
~/.config/docker
~/.local/share/docker
$XDG_RUNTIME_DIR/docker.sock
```

Which belongs to Docker CLI config/contexts? Which are typically rootless daemon config, data directory, and socket? Why can switching from a rootless context to a rootful context change the container list?

### Exercise I — Does `docker export` Save a Database Volume?

A team runs:

```bash
# Command illustration; no need to run:
docker export db-container > db-container.tar
```

and believes they have a database backup because the data directory uses a named volume. Explain why this assumption is wrong. Propose PostgreSQL-aware backups, restore verification, and the difference between image export and data volume backup.

### Exercise J — Migrating Production `data-root`

You are tasked with moving Docker daemon storage to a new disk. List at least 10 critical preflight/migration/verification steps; specifically mention `containerd image store`, volumes, bind mounts, UID/GID/SELinux, backups, downtime, open writes, and rollback.

Why can you not "change one line in `daemon.json` and confidently delete the old `/var/lib/docker` folder"?

### Exercise K — Fixing Permission Denied on a Bind Mount

A container runs as non-root UID 10001. The host source file belongs to UID 0, mode `0600`; bind target `/config/key.pem` is read-only. The app reports it cannot read the file.

Explain the factors of owner/mode, UID/GID mapping, SELinux/AppArmor, and rootless Docker. Propose an appropriate secret provisioning/permissions strategy **without** running `--privileged`, `chmod 777`, or granting raw Docker socket access.

### Exercise L — Changing Log Drivers and Controlling Disk Growth

The daemon uses `json-file` with no rotation configured. One service logs multiple GB per day. Perform the following:

1. Read the daemon and container logging drivers.
2. Propose reasonable `max-size`/`max-file` values per retention/SLO and centralized logging.
3. Explain why changing the default log driver does not automatically reconfigure all existing containers.
4. State how to validate and why you must not manually edit/truncate daemon-owned JSON log files.

### Exercise M — Checking Data Safety When Renaming a Project

Compose has:

```yaml
name: orders_dev
services:
  db:
    image: postgres:17-alpine
    volumes:
      - data:/var/lib/postgresql/data
volumes:
  data: {}
```

Later, top-level `name:` is changed to `orders_test`. Predict the old/new volume names under default settings and explain why the database may appear empty even though the destination stayed the same. List **read-only** commands to locate the old volume; do not delete, prune, or overwrite with a restore before verifying.

### Exercise N — True/False Classification

| Statement | Assessment |
| --- | --- |
| "`DockerRootDir` is always a directory on the machine running the Docker CLI." | **False** for remote/Desktop contexts |
| "`/app/data` inside a container must be `/app/data` on the host." | **False** |
| "`docker volume inspect` returns `Mountpoint` from the volume driver/daemon." | **True** |
| "Named volumes persist by default after container removal unless explicitly deleted." | **True**, within the appropriate storage backend |
| "A writable layer persists permanently after removing the container." | **False** |
| "On a fresh Engine 29 install, the containerd image store may use a separate root." | **True** |
| "Changing `data-root` also automatically moves the containerd root." | **False** with the containerd image store |
| "`docker ps --size` measures both database volumes and all logs." | **False** |
| "Bind mounts point to a source on the Docker daemon host." | **True**; Docker Desktop has a supporting file-sharing layer |
| "`tmpfs` is intended for database data that must survive restarts." | **False** |
| "`docker export` always includes mounted data volumes." | **False** |
| "A file existing in an image can be obscured by a mount in the container." | **True** |
| "Having a volume means having a backup." | **False** |
| "`docker system prune` is the safest way to fix every storage error." | **False** |

### Lesson Completion Criteria

| Competency | Evidence of mastery |
| --- | --- |
| Daemon identification | Knows `docker context show` and `DockerRootDir` belong to the active daemon |
| Backend distinction | Analyzes classic `overlay2` and containerd image store from Engine metadata |
| Filesystem understanding | Explains image layers, writable layers, mount namespaces, virtual filesystems |
| Mount mapping understanding | Reads `Type`/`Source`/`Destination`/`RW` in `docker inspect` |
| Volume understanding | Finds volume `Name`/`Mountpoint` via Docker API without editing directly |
| Bind understanding | Distinguishes daemon host source from container target and client machine |
| tmpfs understanding | Explains data loss on container stop/restart |
| Practice | Demonstrates the 4 lifecycles in a lab without real data |
| Security boundary | Never grants raw daemon storage/socket to untrusted apps |
| Capacity operations | Understands `docker system df -v` and areas not fully measured |
| Backup | Does not confuse volumes/`docker export` with consistent backups |
| Migration | Understands `data-root`/containerd root/permissions and rollback |
| Investigation | Identifies the right failing layer before deleting/editing data |

## 19. Operational Checklist for Docker Storage Before Infrastructure Changes

A checklist has value only when each conclusion is backed by **evidence and the right daemon/context**.

| Check | Question | Evidence/source |
| --- | --- | --- |
| Docker context | Are you controlling the right Docker daemon and host? | `docker context show`, `docker version` |
| Installation mode | Rootful, rootless, Desktop VM, or remote? | Daemon info/config and host owner |
| Docker `data-root` | Which path is `DockerRootDir`? Is it customized? | `docker info --format '{{.DockerRootDir}}'` |
| Image store backend | Classic graphdriver or containerd snapshotter? | Docker version, `.Driver`, `.DriverStatus` |
| Containerd root | Where do image contents/snapshots actually live under the new backend? | Containerd config, storage backend evidence |
| Root filesystem capacity | How many bytes/inodes remain on each filesystem? | OS/VM disk usage, quotas, and alerts |
| Image layers | Are there shared/unused images/caches? | `docker system df -v`, builder inventory |
| Container writable layer | Is business data being written into the layer? | `docker container diff`, app config, `ps --size` |
| Logs | Are logging driver/retention/rotation reasonable? | `docker info .LoggingDriver`, container `LogConfig` |
| Named volumes | Are volume owner, name, driver, scope, and mountpoint clear? | `docker volume inspect`, labels |
| Anonymous volumes | Are there volumes with unclear owner/lifecycle needing review? | Volume inventory and references |
| Bind mounts | Which daemon host owns the source; are path/owner/ACL right? | Container `.Mounts`, Compose config, host config |
| tmpfs | Could the app mistake temporary storage for persistent storage? | Runtime mounts, app storage policy |
| Image mount obscuring | Does a mount obscure necessary image files? | `.Mounts` and lab verification |
| Project identity | Do `-p`/`name:`/`external` alter volume names? | `docker compose config`, labels/resources |
| Secrets | Are secrets present in images, logs, daemon storage, or backups? | Supply-chain/secret scanning and review |
| Database consistency | Are backups application-consistent and restore-tested? | DB backup logs + restore rehearsal |
| Storage migration | Is there a separate plan for `DockerRootDir`/containerd root? | Change plan, host/backend version |
| Security | Who can access the Docker API, host paths, and `data-root`? | Unix ACL/IAM, daemon access review |
| Rollback | Can applications and data be restored within RPO/RTO? | Backups and tested runbooks |

### 19.1. Preflight for a "Disk Cleanup" Operation

**Never** start with `prune`. Record:

```text
Approved host/daemon/context: ____________________________
Docker Root Dir / backend: _______________________________
containerd root (if used): _______________________________
Full FS / quota / inode status: __________________________
Image/cache/container/volume/log category causing growth: _
Resource owner / business dependency: ____________________
Backup/restore tested: ___________________________________
Change window + rollback owner: __________________________
Planned Docker API command and deletion scope: ___________
Post-change application + data verification check: _______
```

Only after confirming a resource is authorized for deletion and its data is no longer needed (or has proper backup/recovery) should you consider a policy-compliant cleanup command.

### 19.2. Preflight for Changing Storage Paths or Migrating a Docker Host

Separate three things:

1. **Daemon/runtime configuration:** `data-root`, containerd root, logging, storage driver/snapshotter, rootless/permissions.
2. **Application data:** volumes, bind-mounted files, external storage, databases, secrets/backups.
3. **Deployment model:** Compose files, project name, images, networks, ports, environment, healthchecks, registry access.

Moving one **does not automatically move the other two**. A new host with the right image yet missing DB volumes still lacks state. A restored volume without matching connectivity/secrets will still fail to run the app. Changing the storage backend without migrating image references properly can show an empty image list in the CLI even though old bytes remain on disk.

### 19.3. Post-Migration Verification Flow

```text
Right context/host
    ↓
Docker Engine + containerd backend healthy
    ↓
DockerRootDir / containerd root match plan
    ↓
Images/container inventory reasonable
    ↓
Volume/bind mounts have right Source, Destination, RW
    ↓
Applications start and healthchecks pass
    ↓
App reads/writes right data using expected credentials/roles
    ↓
Backups, logs, monitoring, and rollback remain functional
```

If any step fails, **keep the old copy/data source** and investigate per plan before proceeding or deleting storage.

## 20. Conclusion

Docker does not provide a simplistic mapping like "every `/data` file in a container lives at `/var/lib/docker/data` on the host." A container sees a root filesystem assembled from image layers and a writable layer, **plus mounts** such as volumes, bind mounts, and tmpfs. A container path is a **destination in a mount namespace**; knowing where data actually comes from requires inspecting mount type, source, daemon host, and storage backend.

On rootful Linux, the Docker daemon commonly uses `data-root=/var/lib/docker`, but **fresh installations of Docker Engine 29.0+ using the containerd image store** can store image contents and snapshots in a **separate containerd root** such as `/var/lib/containerd`. Linux rootless, Docker Desktop, and Windows have different paths/models. Therefore, never use knowledge of one default path to guess data locations across all hosts and versions; always begin with `docker context show`, `docker info`, and storage backend metadata.

**Named volumes** separate data from container writable layers, **bind mounts** bring host paths into containers, **tmpfs** holds temporary data, and **image/writable layers** serve packaging and container lifecycles. A persistent volume **is not automatically a backup**, a read-only mount **is not automatically encryption**, and writable layer size **is not total Docker disk usage**. Logs, BuildKit caches, containerd snapshots, and Docker Desktop VM disk images all require evaluation within their proper scopes.

The safe operational workflow is **identify the right daemon → classify data → inspect mounts/ownership/backend → measure usage → verified backup/restore → planned change → re-verify**. Never manually delete or modify internal Docker/containerd directories just because they look like ordinary directories on the host.

## References

The official resources below serve as references for behavior by specific **Engine version, storage backend, and OS/VMM**. As Docker updates storage implementations, always check the documentation matching your actual daemon version before acting.

- [Docker Docs — Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): default data directories for Linux/Windows, `data-root`, and containerd image store notes.
- [Docker Docs — containerd image store with Docker Engine](https://docs.docker.com/engine/storage/containerd/): Docker Engine 29+, snapshotters, separate containerd storage root, and backend switching visibility.
- [Docker Docs — Docker Engine 29 release notes](https://docs.docker.com/engine/release-notes/29/): default containerd image store on fresh installs from 29.0, changes, and compatibility.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): image/container layers, volumes, bind mounts, tmpfs, and persistence choices.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): copy-on-write, image layers, and classic drivers.
- [Docker Docs — Select a storage driver](https://docs.docker.com/engine/storage/drivers/select-storage-driver/): backend snapshotters vs. classic storage drivers per host.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): creating, inspecting, volume copy-up, lifecycle, and volume drivers.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source vs. container target, remote daemon, mount obscuring, and permissions.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary in-memory mounts and lifecycle.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/), [Rootless mode tips](https://docs.docker.com/engine/security/rootless/tips/): rootless data directory, socket, and daemon configuration.
- [Docker Docs — Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): VM resources, file sharing, and disk image location.
- [Docker Docs — Docker Desktop for Linux FAQs](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/linuxfaqs/): `desktop-linux` context and VM disk image semantics.
- [Docker Docs — Docker Desktop for Mac FAQs](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/macfaqs/): storage inside the Linux VM disk image and changing location safely.
- [Docker Docs — Docker Desktop backup and restore](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/): backing up/restoring VM/disk image data.
- [Docker Docs — Docker system df](https://docs.docker.com/reference/cli/docker/system/df/): Docker disk usage statistics and `--verbose`.
- [Docker Docs — Docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): `Driver`, `Name`, `Mountpoint`, `Scope`.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container configuration, mounts, graph driver metadata, and state.
- [Docker Docs — Docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): changes in the container filesystem.
- [Docker Docs — Docker container export](https://docs.docker.com/reference/cli/docker/container/export/): exporting a container filesystem and limits regarding mounted volumes.
- [Docker Docs — Docker image save](https://docs.docker.com/reference/cli/docker/image/save/): exporting image layers/metadata; does not replace volume backups.
- [Docker Docs — Docker Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): project-scoped volume names, external volumes, and driver options.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): Compose model after merge/interpolation and host paths.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): daemon/container logging drivers, default `json-file`, rotation.
- [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): log file management, rotation, and warnings against manual file edits.
- [Docker Docs — Build cache management](https://docs.docker.com/build/cache/): BuildKit cache mechanics and cleaning by builder/lifecycle.
