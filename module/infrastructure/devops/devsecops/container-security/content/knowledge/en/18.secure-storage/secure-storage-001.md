# Distinguishing Writable Layer, Volume, Bind Mount, and tmpfs

> **Chapter:** Secure Storage  
> **Lesson:** Distinguishing Writable Layer, Volume, Bind Mount, and tmpfs  
> **Scope:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers from image build, vulnerability scanning, SBOM generation, and registry protection to privilege limits, secrets management, and runtime monitoring. This lesson focuses on **where data is written, who can read it, how long it persists, and how it is deleted/restored** when running containers.

## 1. Why Is Choosing a Storage Mechanism Also a Security Decision?

A container can run with a non-root UID, `capabilities.drop: ["ALL"]`, and a signed image. However, if the container mounts a directory containing the host's SSH keys or has write access to a production data volume, compromising the application process can still lead to data theft or modification of critical data.

Conversely, placing a password into a file under `/tmp` in the writable layer does not turn it into a safe secret: the file can leak into debugging tools, filesystem snapshots, `docker commit` workflows, logs, or host-level backups. Choosing `tmpfs` reduces certain write paths to storage devices, but it does not automatically provide encryption or guarantee complete erasure in every situation.

**Four questions to ask for every path the application reads/writes:**

1. **Storage location:** Do the data bytes reside in the writable layer, a Docker volume, a host path via a bind mount, or a `tmpfs` filesystem in memory?
2. **Lifecycle:** Does the file survive when the process stops, the container is removed, the Pod is recreated, the node dies, or the PVC is deleted?
3. **Access scope:** Which user/container/Pod/node has permission to read and modify that file?
4. **Protection controls:** Does it require read-only mode, file permissions, encryption, backup, restore, quota, audit, or a limited lifetime?

### Learning Objectives

After this lesson, learners can:

- Explain read-only image layers and the **container writable layer**, copy-on-write, whiteouts, and the ephemeral nature of the writable layer.
- Distinguish **Docker named/anonymous volumes**, **bind mounts**, and **tmpfs** in terms of location, sharing, lifecycle, and operational responsibility.
- Accurately map concepts to Kubernetes: container writable rootfs, default `emptyDir`, `emptyDir.medium: Memory`, `hostPath`, and PVC/CSI.
- Identify risks of mounting host sockets, modifying host files, storing secrets in layers, or leaving a volume unprotected.
- Appropriately use `--read-only`, `--mount ... readonly`, `--tmpfs`, and `readOnlyRootFilesystem`.
- Run two Docker/Kubernetes labs to test where writes succeed, which data survives container/Pod recreation, and which data does not.
- Build a minimum storage policy for configuration files, secrets, caches, business state, and backups.

**Environment:** Linux containers on Docker Engine or Kubernetes with Linux nodes. Windows containers have a different filesystem model and mount features; Linux `tmpfs` commands do not apply verbatim.

## 2. The Big Picture: Image Layers, Writable Layer, and Mounts

A container image consists of read-only filesystem layers plus metadata/config. The runtime provides a writable filesystem layer per container; mounts are attached at specific paths inside the container's filesystem namespace.

```mermaid
flowchart TB
  I["Image: read-only layers"] --> U["Union filesystem / container rootfs"]
  W["Container's own writable layer"] --> U
  U --> P["Process sees /app, /tmp, /data, /run"]
  V["Docker-managed volume"] --> D["/data (overlays path)"]
  B["Specified host directory"] --> H["/host (bind mount)"]
  T["Linux tmpfs in memory"] --> R["/run/private (tmpfs)"]
  P --> D
  P --> H
  P --> R
```

**A mounted path can obscure the original image content at that path.** For example, if an image contains `/data/default.json`, mounting a bind mount onto `/data` causes the container to see the contents of the host directory instead of the file in the image. Mount behavior also has a specific characteristic with an **empty Docker volume** initialized from image contents (analyzed in Section 5).

### 2.1. Quick Comparison Table

| Mechanism | Typical Data Location | Survives Container Removal? | Shared Between Containers? | Primary Controls |
| --- | --- | --- | --- | --- |
| **Writable layer** | Container runtime storage backend, container-specific layer | **Should not be expected**; layer is discarded when container is removed | Not directly as a shared store between containers | Read-only rootfs, avoid writing data that must be retained |
| **Docker volume** | Storage managed by Docker/volume driver, local or remote | **Possible**; named volumes usually exist independently | Can be mounted into multiple containers depending on config/driver | Mount permissions, ownership, backup, driver, encryption |
| **Bind mount** | Specific host path or filesystem visible to host | **Yes** because data belongs to the host path | Possible, if containers mount the same path | Path selection, host permissions, `readonly`, SELinux/LSM |
| **tmpfs** | Memory-backed filesystem managed by the Linux kernel | **No** after mount/container ends | Not a persistent volume for independent containers to share automatically | Size limit, RAM/swap, file mode, process permissions |
| **Kubernetes default `emptyDir`** | Node-backed ephemeral storage, Pod-scoped | No after Pod deletion; **can survive container restarts within the same Pod** | Containers **within the Pod** mounting that volume | Volume size, ephemeral-storage, file permissions, node pressure |
| **Kubernetes `emptyDir.medium: Memory`** | tmpfs mounted by kubelet for the Pod | No after Pod deletion; survives container restarts in the same Pod | Containers within the Pod | RAM, memory limits, sizeLimit, file permissions |
| **Kubernetes PVC/CSI volume** | Backend provisioned by StorageClass/CSI provider | Depends on PVC/PV/reclaim policy and backend; typically used for persistence | Depends on access mode and driver | Storage permissions, encryption, snapshot, backup/restore |
| **Kubernetes `hostPath`** | Specific file/directory on the node | Yes on that node | Possible across Pods granted corresponding mounts | Admission, hostPath restrictions, node trust boundary |

Do not infer that a technique storing data "in RAM" is automatically secure, or that a technique "using a volume" is automatically durable. You must evaluate node failure, backups, storage drivers, and actual access permissions.

## 3. Writable Layer: Writable, Not Persistent Storage

### 3.1. How Does Copy-on-Write Work?

With a storage driver like OverlayFS/overlay2, a container typically sees a **merged view** of the read-only image layers (lower) and the writable layer (upper). When writing to a file that only exists in lower, the system can **copy-up** to upper and then modify the copy. When deleting a file originating from the image, the system uses a marker (whiteout) to hide the file from the merged view.

```text
Image lower layers (immutable):
  /app/server
  /etc/default.conf
  /data/seed.txt

Container A writable layer:
  /etc/default.conf      <- modified copy
  /tmp/session.log       <- new file
  [whiteout /data/seed.txt] <- hides image file

Container B writable layer:
  (independent from container A)
```

**Security and operational consequences:**

- Two containers created from the same image **do not share a writable layer** as a common store. Writing to container A's `/tmp` does not make that file automatically appear in container B.
- Restarting **the same Docker container object** may preserve the writable layer because the container has not been removed; however, removing and creating a new container does not restore that layer. Do not treat restart and recreate as the same operation.
- In Kubernetes, a container recreated by the runtime can get a fresh writable-layer filesystem even though the Pod is still the same Pod; **do not use rootfs to store state that must survive a container restart**.
- Deleting or modifying a file in the merged filesystem **does not remove secret bytes from published lower image layers**. If a secret was ever `COPY`'d into an image, the image/registry/cache must be treated as containing that secret.
- Copy-up of large files can cause space and I/O pressure; many write operations generate unexpected container ephemeral storage usage.
- There is no guarantee that a Docker volume backup system will back up the writable layer; these are two distinct mechanisms.

### 3.2. What Is the Writable Layer Suitable For?

Data that **can be lost when the container is replaced** and does not contain sensitive secrets: trivial temporary files, certain regenerable caches, or very brief debug output. However, production policies are usually safer and easier to control when enabling a **read-only root filesystem** and dedicating constrained writable mounts for paths that genuinely need them.

**Should not be kept in the writable layer:** primary databases, uploaded files that must be retained, long-lived private keys, session state requiring durability, the sole audit evidence, or the sole backup copy.

### 3.3. `docker commit` Is Not an Application Backup Tool

Some people use `docker commit` to "save data" from a container. This approach introduces risks:

- Can pull temporary data, tokens/secrets, or unwanted files into a new image.
- Does not create a consistent backup for an actively written database.
- Docker volume/bind mounts **are not included** in a committed image under normal semantics; thus critical data is easily omitted.
- Fails DevSecOps policies for source provenance, image signing, and reproducibility.

Build images through an input-controlled pipeline, and back up state from the appropriate storage/backend.

## 4. Docker Volume: Data Managed by the Storage Subsystem

Docker volumes decouple data from container lifecycles. With the **local volume driver**, data typically resides under the Docker data root (for example `/var/lib/docker/volumes/...` on standard Linux); other drivers may use NFS, cloud, or specialized storage. The actual path should be obtained via configuration/driver rather than hard-coded or accessed directly inside the Docker data root.

### 4.1. Named Volumes and Anonymous Volumes

- **Named volume:** has an explicit name, such as `orders-db-data`. Removing a container does not delete a named volume by default; it can be remounted to another container, snapshotted, and managed with its own lifecycle.
- **Anonymous volume:** created by Docker with an automatic name/ID. It may still persist if a container is removed in certain workflows; when running `docker run --rm`, anonymous volumes attached to the container are typically cleaned up according to that command's semantics. Do not rely on random names to manage important data records.
- **A bind mount is not a Docker volume:** mounting a host path via the Docker CLI does not turn host data into a named volume.

Example:

```bash
docker volume create orders-db-data

docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app \
  alpine:3.21 sh -c 'echo "training-data" > /var/lib/app/example.txt'

docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app,readonly \
  alpine:3.21 cat /var/lib/app/example.txt
```

**Expected result:** the second run reads back `training-data` even though the previous container was removed. That is the persistence of a **named volume**, not of the writable layer. This is a learning example; do not create generic named volumes on production daemons or shared runners without checking ownership.

### 4.2. An Overlooked Detail: Volume Initialization from the Image

When an **empty volume** is mounted onto a directory that **already has data in the image filesystem**, Docker can copy the existing content at that path into the volume upon initialization. This differs from a bind mount: a bind mount typically **obscures** the original files at the target path.

To avoid accidentally copying image data into an empty volume, Docker supports the **`volume-nocopy`** option:

```bash
docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app,volume-nocopy \
  alpine:3.21 ls -la /var/lib/app
```

This option applies when the volume is new/empty; it does not delete data already present in the volume. **Do not place secrets in an image even if you expect a mount to cover them**: the content can still remain in image layers, registries, and build caches.

### 4.3. Volume Limitations

- A volume can be written concurrently by multiple containers if mounted by both and permitted by the driver; that **does not guarantee** data safety with multiple writers or shared SQLite/file-based DBs.
- Containers need the right UID/GID or permissions for the mount; container `root`, user namespaces, and drivers affect effective permissions.
- Long-lived named volumes also mean sensitive data can continue existing after containers are no longer running.
- Docker volumes by default **do not provide automatic backup, encryption, access audit, or replication** for every storage type. Capabilities depend on the backend and operational policies.
- `docker volume prune` can delete volumes no longer referenced by containers according to that command version's rules; do not run it in environments with critical state without carefully reviewing the impact.

## 5. Bind Mount: Direct Access to a Host Path

A bind mount maps an existing file/directory on the **host as seen by the Docker daemon** into the container. It is very useful for bringing source code into a container during development, but it is a trust boundary that must be tightly controlled.

Read-only example:

```bash
docker run --rm \
  --mount type=bind,source=/srv/app-public-config,target=/etc/app/config,readonly \
  alpine:3.21 ls -la /etc/app/config
```

Prerequisite: the path `/srv/app-public-config` **already exists** on the host accessible to Docker. `readonly` blocks writes through that mount via the corresponding kernel/runtime mechanism; it **does not** prevent the container from reading sensitive data if the operator accidentally points to a secret directory.

### 5.1. Differences from Volumes

| Question | Docker Volume | Bind Mount |
| --- | --- | --- |
| Who chooses the physical path location? | Docker/driver | The operator explicitly specifies the host path |
| Depends on host directory layout? | Generally less so with local volumes/drivers | Very clearly; missing or wrong path causes errors or misgranted access |
| Can data reside outside Docker data root? | Yes, depending on driver | Yes, wherever the host path points |
| Can mount mechanism obscure image files? | Yes, with special empty-volume initialization semantics | Yes, generally does not auto-copy image data to host |
| What must be protected? | Volume, driver/backend, and principals allowed to mount | Host path, symlinks, ownership, and all host processes |

With the Docker CLI, **`--mount type=bind` typically requires the source path to exist**; the short syntax `-v host:container` can auto-create missing host directories in some cases, leading to hard-to-spot typos. For critical paths, prefer explicit configuration and verify the actual source.

### 5.2. `hostPath` and Docker Socket Risks

Avoid mounting the following into untrusted workloads:

- `/var/run/docker.sock` or container runtime Unix sockets.
- Directories containing SSH keys, cloud credentials, kubelet certificates, or node service account secrets.
- `/etc`, `/root`, `/proc`, `/sys`, block devices, and sensitive system directories.
- Host paths allowing a container to modify scripts, binaries, or configs that host/root/other services trust.

**Mounting the Docker socket typically grants very broad control over the Docker daemon**, potentially equivalent to high host privileges depending on configuration. `readOnly: true` on a Unix socket is not a reliable way to isolate API permissions: a process can still connect to the socket and send requests. Therefore, mounting the Docker socket read-only must not be treated as a sufficient remediation.

### 5.3. Read-Only Bind Mounts Still Require Verification

- Read-only prevents certain modifications **through that mount**, but does not help if the mounted host data should not be readable in the first place.
- If the container has another access path to the same data, a read-only policy on one mount does not protect the other path.
- Symlinks, mount propagation, user namespaces, and nested bind mounts can affect access scope; inspect the real path and how the runtime/kernel applies the mount.
- On hosts using SELinux, Docker provides labeling options such as `:z` or `:Z` for bind mounts in specific situations; **do not arbitrarily relabel** system directories or shared data.
- For production, grant narrow directories, read-only where possible, clear ownership, and avoid mounting a broad host path just to read a single config file.

## 6. tmpfs: In-Memory Filesystem, Not an "Automatically Safe Secret Vault"

Linux `tmpfs` is a memory-backed filesystem managed by the kernel. When a container uses Docker `--tmpfs`, the mount typically lives for the container's lifecycle and **does not become a Docker named volume**. Unlike disk-backed volumes, the data is not intended to persist after the mount is unmounted or the container is removed.

Example:

```bash
docker run --rm \
  --read-only \
  --tmpfs /run/app:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    printf "temporary\n" > /run/app/cache.txt
    cat /run/app/cache.txt
  '
```

**Expected result:** the file can be written/read inside the container, but does not exist in a new container with a fresh tmpfs. `--read-only` blocks writes to the root filesystem; a separately mounted tmpfs remains writable if permissions allow.

### 6.1. Misconceptions to Avoid

1. **Does not mean "encrypted"**: tmpfs does not automatically encrypt content in memory.
2. **Does not guarantee never touching disk**: depending on kernel/host configuration, memory-backed content can interact with swap or dump/snapshot mechanisms. If non-persistence to disk is required, control host swap/dumps and the threat model.
3. **Does not prevent other processes in the same trust zone from reading files** if permissions/mounts allow; appropriate UID/GID, file modes, and container separation are needed.
4. **Not suitable for data needing recovery** after container/Pod deletion.
5. **Not resource-free**: data consumes memory and can contribute to memory pressure/OOM or trigger scheduler/eviction effects, depending on OS and cgroups.
6. **Does not replace a secret manager**: certs/passwords still require provenance, TTL, rotation, audit, and revocation.

### 6.2. When to Use tmpfs?

- Short-lived tokens/keys **already issued with proper identity** that need a temporary file for a legacy application, with restricted permissions.
- Sockets or short-lived process state files.
- `/run` directories, ultra-short caches, or temporary files that can be lost entirely.

Still enforce **size limits**, sufficiently narrow permissions, mount flags `nosuid/nodev/noexec` if compatible with the application, and never emit secret contents to logs/traces.

## 7. Selection Rules by Data Type

| Data | Options to Consider | What to Avoid |
| --- | --- | --- |
| Binaries, libraries, immutable config files | Verified image, read-only rootfs | Overwriting binaries in the writable layer |
| Non-sensitive deployment config | Read-only ConfigMap/volume or appropriate runtime config | Bind-mounting entire sensitive host directories |
| Short-lived secrets | Secret projection, CSI/secret agent, or dedicated tmpfs with proper identity | Baking into images, logs, Dockerfile, ConfigMap |
| Regenerable cache | `emptyDir`/tmpfs with quota or dedicated cache backend | Letting cache exhaust ephemeral-storage or RAM |
| Database/queue state | PVC/CSI or managed storage service, consistent backups | Rootfs/writable layer/emptyDir if persistence is required |
| Uploaded files to retain | Object storage or PVC with required backup/HA | Storing under `/tmp` and expecting survival across Pod restarts |
| Temporary debug/traces | stdout/central logging, TTL-bounded volume | Storing tokens/secrets or leaving volumes indefinitely |
| Host config genuinely needed for reading | Minimal, **read-only, reviewed** bind mount/hostPath | Mounting `/etc`, `/var/run`, or broad Docker socket |
| Data shared across multiple Pods | Network/object storage service or CSI supporting access mode and consistency | Using `emptyDir` assuming it shares across Pods |

**There is no single "best" option for all data.** Survival across Pod/node/cluster failures, latency, concurrency, encryption policies, and workload trust level determine the right solution.

## 8. Lab A — Observing All Four Storage Types with Docker

**Objective:** create non-sensitive dummy data in the writable layer, a named volume, a read-only bind mount, and tmpfs; remove the container; compare which data survives. Then enable read-only rootfs, drop capabilities, and test write permissions.

**Prerequisites:** Docker Engine running Linux containers, permission to invoke Docker CLI, Bash, and ability to pull `alpine:3.21`. Run on a **dedicated lab machine/VM**, not on a production host or shared runner. The variables below must be used **within the same Bash session** to avoid accidentally deleting someone else's resources.

### Step 1 — Prepare a Dedicated Named Volume and Host Directory

```bash
set -eu

LAB_HOST="$(mktemp -d /tmp/secure-storage-lab.XXXXXX)"
LAB_VOL="secure-storage-lab-$(date +%s)-$$"

printf 'public config for training\n' > "$LAB_HOST/host-note.txt"
docker volume create "$LAB_VOL"

printf 'Lab host dir: %s\nLab volume: %s\n' "$LAB_HOST" "$LAB_VOL"
```

`LAB_HOST` is a host directory **created specifically for the lab**, not pointing to the root filesystem or a directory containing secrets. Do not run the lab without verifying this path.

### Step 2 — Write to Writable Layer, Volume, and tmpfs; Read Bind Mount

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    printf "upper only\n" > /tmp/upper-marker
    printf "volume survives\n" > /data/volume-marker
    printf "memory only\n" > /run/session/memory-marker
    cat /host/host-note.txt
    for p in /tmp/upper-marker /data/volume-marker /run/session/memory-marker; do
      test -f "$p" || exit 1
      printf "FOUND %s\n" "$p"
    done
  '
```

**What to observe:**

- `/tmp/upper-marker` is a new file in the container's rootfs writable layer.
- `/data/volume-marker` resides in the Docker-managed named volume.
- `/run/session/memory-marker` resides in **this container's** tmpfs.
- `/host/host-note.txt` is a file on the host visible through the read-only bind mount.

In this step of Lab A, the process runs under the UID configured by the image by default, typically root for Alpine demos. This is **not** a production baseline; the lab first tests data location and lifecycle, then runs least-privilege tests in Step 4.

### Step 3 — Create a New Container and Compare Surviving vs. Lost Data

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    test ! -e /tmp/upper-marker && echo "PASS: old writable layer gone"
    test -f /data/volume-marker && echo "PASS: named volume retained data"
    test ! -e /run/session/memory-marker && echo "PASS: fresh tmpfs is empty"
    test -f /host/host-note.txt && echo "PASS: bind mount still readable"
  '
```

**Expected result:** all four checks PASS. This compares against **a new container after the old container was removed by `--rm`**. If you only `docker stop` then `docker start` the same container, the writable layer may remain; that does not make it persistent storage.

Note: individual `test ... && echo` commands in shell may not fail the whole command if the first test fails; for strict verification, check **each PASS line** or combine with `set -e` and mandatory expressions. For example, you can re-run with the following assertion block:

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --tmpfs /run/session:rw,size=16m \
  alpine:3.21 sh -ec '
    test ! -e /tmp/upper-marker
    test -f /data/volume-marker
    test ! -e /run/session/memory-marker
    echo "PASS: expected persistence semantics"
  '
```

### Step 4 — Run Non-Root + Read-Only Rootfs + Least-Privilege Mounts

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --mount "type=volume,source=$LAB_VOL,target=/data,readonly" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    test -r /data/volume-marker
    test -r /host/host-note.txt
    if (printf "bad\n" > /tmp/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only rootfs"; exit 1
    fi
    if (printf "bad\n" > /data/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only volume"; exit 1
    fi
    if (printf "bad\n" > /host/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only bind mount"; exit 1
    fi
    printf "good\n" > /run/session/allowed
    test -f /run/session/allowed
    echo "PASS: rootfs, volume and bind are RO; tmpfs writable"
  '
```

**Expected result:** rootfs, named volume, and bind mount are not writable; tmpfs still allows UID 10001 to write thanks to the chosen lab mode. Because the named volume was created in the lab with regular files typically world-readable, non-root can read the marker; if not, inspect actual permissions and fix via standard procedures rather than enabling privileged mode.

**Test limitations:** Does not prove the host has encryption or backups enabled; does not prove no other process can read the files. This test only demonstrates the read/write mechanisms granted inside a specific container.

### Step 5 — Observe How Docker Manages the Volume

```bash
docker volume inspect "$LAB_VOL" \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'

docker volume ls --filter "name=$LAB_VOL"
```

There is no need to directly open Docker's internal volume directories in `/var/lib/docker`, especially on multi-user hosts. Remote drivers have different semantics. **Do not** use `docker volume prune`, `docker system prune`, or delete backend storage to clean up the lab.

### Step 6 — Clean Up Only the Created Resources

Execute only after verifying the values of both variables:

```bash
printf 'Deleting lab volume=%s hostdir=%s\n' "$LAB_VOL" "$LAB_HOST"

case "$LAB_VOL" in
  secure-storage-lab-*) docker volume rm "$LAB_VOL" ;;
  *) echo "Refuse: wrong lab volume"; exit 1 ;;
esac

case "$LAB_HOST" in
  /tmp/secure-storage-lab.*)
    rm -- "$LAB_HOST/host-note.txt"
    rmdir -- "$LAB_HOST"
    ;;
  *) echo "Refuse: wrong lab host dir"; exit 1 ;;
esac
```

If `docker volume rm` reports the volume is in use, stop and identify which container still mounts it; do not force-remove containers that do not belong to the lab.

## 9. Kubernetes: Do Not Map Docker Names One-to-One to Pod Volume Names

Kubernetes uses APIs and lifecycles different from the Docker CLI. Some useful comparisons:

| Docker Context | Nearest Kubernetes Equivalent | Important Differences |
| --- | --- | --- |
| Container writable layer | Per-container writable rootfs managed by CRI | Does not persist across container recreation; kubelet can count it toward ephemeral storage |
| Named Docker volume | PVC → PV/CSI volume for retained data | PVC is tied to cluster/namespace, StorageClass, reclaim policy, and backend |
| Bind mount host path | `hostPath` | Very high node filesystem risk; Pod Security Restricted forbids hostPath |
| Docker tmpfs | `emptyDir.medium: Memory` | Scoped to **Pod lifecycle**, shared between containers in Pod; has memory accounting |
| Disk-based temporary dir | `emptyDir: {}` | Scoped to Pod and node ephemeral storage; distinct from PVC |
| Docker read-only rootfs | `securityContext.readOnlyRootFilesystem: true` | Only the container root filesystem; does not automatically make all volumes RO |
| Docker mount `readonly` | `volumeMounts[].readOnly: true` | Write access still depends on other mounts, driver, and OS |

**Do not assume `emptyDir` behaves like a Docker named volume**: both disk-backed `emptyDir` and memory-backed `emptyDir` are cleaned up when the **Pod is deleted**, though data can survive container restarts within the Pod. Rescheduling to another Pod does not preserve that data.

### 9.1. VolumeMount and Volume Are Different

Kubernetes defines storage sources in `spec.volumes` and attaches them to each container in `containers[].volumeMounts`. The same Pod volume can be mounted into multiple containers in the Pod; if only one container needs a secret or dataset, **do not mount it into the remaining containers**.

`readOnlyRootFilesystem: true` does not prevent writing to a read-write mounted `emptyDir` or PVC. To make a mount read-only, set `readOnly: true` on the corresponding container's mount and verify behavior. A read-only mount **does not protect secrets from being read** by an authorized process.

## 10. Kubernetes `emptyDir`: Disk or tmpfs Tied to Pod Lifecycle

`emptyDir` is created when a Pod is assigned to a node, is initially empty, and is deleted when the Pod no longer exists on that node according to kubelet lifecycle management.

Two types:

```yaml
volumes:
  - name: disk-cache
    emptyDir:
      sizeLimit: 64Mi
  - name: memory-cache
    emptyDir:
      medium: Memory
      sizeLimit: 24Mi
```

**Disk-backed emptyDir:**

- Uses node temporary storage; data can reside on the node's filesystem and is subject to resource eviction policies.
- Data in default `emptyDir`, along with container writable layers and logs, can contribute to the Pod's **ephemeral-storage usage**.
- `sizeLimit` is a limit for the volume; it does not replace `ephemeral-storage`/node capacity limits or cluster-wide quota controls.
- If the node is lost or the Pod is deleted, there is no guarantee of data recovery.

**Memory-backed emptyDir:**

- Kubelet mounts `tmpfs`; files inside count toward the writing container's **memory usage** under kernel/cgroup mechanisms.
- `sizeLimit` helps bound the filesystem, but does not automatically guarantee total Pod memory usage stays within limits; a container can OOM if it exceeds its memory limit.
- Data survives container restarts within the same Pod, but does not survive Pod deletion and recreation.
- It does not auto-encrypt, does not auto-rotate secrets, and may be affected by swap/dumps depending on host configuration.

### 10.1. When to Use emptyDir?

| Need | Preference | Reason |
| --- | --- | --- |
| Small, regenerable web cache | Disk emptyDir with quota | No PVC needed, avoids writing to rootfs |
| Very small temporary files, short TTL | Memory emptyDir with sizeLimit | Reduces dependency on disk-backed filesystem |
| Exchange files between app and sidecar in the **same Pod** | emptyDir, restricted file permissions | Shared under the same Pod lifecycle |
| Database that must survive Pod replacement | **Do not use emptyDir** | Must use PVC/managed DB |
| Application secrets | Projected Secret/CSI/agent; memory volume as auxiliary when needed | EmptyDir does not have a secret store security model |

## 11. Lab B — Read-Only Rootfs with Disk emptyDir and Memory emptyDir

**Objective:** use a non-root Linux Pod with a read-only rootfs and two separate temporary volumes; observe write permissions and verify that when the **Pod is deleted and recreated**, both `emptyDir` regions lose their data.

**Prerequisites:** test Kubernetes cluster with Linux nodes, permissions to create namespaces/Pods, DNS/registry access for `busybox:1.36.1`. May require an administrator to grant namespace permissions; do not modify or delete production namespaces.

### Step 1 — Create Lab Namespace and Pod

Save the manifest to `secure-storage-lab.yaml` **in the learner's practice environment**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secure-storage-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-probe
  namespace: secure-storage-lab
  labels:
    app: storage-probe
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 256Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: disk-work
          mountPath: /work/disk
        - name: memory-work
          mountPath: /work/ram
  volumes:
    - name: disk-work
      emptyDir:
        sizeLimit: 64Mi
    - name: memory-work
      emptyDir:
        medium: Memory
        sizeLimit: 24Mi
```

In many Linux deployments, `fsGroup: 10001` helps non-root processes write to `emptyDir` via group ownership; exact permission details depend on volume type, kubelet, and runtime. Do not resolve errors by setting `privileged: true` or uncontrolled `chmod 777`. For Pod Security Restricted, NNP, non-root, seccomp, and capability drops are explicitly configured.

### Step 2 — Apply and Check Status

```bash
kubectl apply -f secure-storage-lab.yaml

kubectl -n secure-storage-lab wait \
  --for=condition=Ready pod/storage-probe --timeout=120s

kubectl -n secure-storage-lab get pod storage-probe -o wide
```

If the Pod is not Ready, use `kubectl describe pod` to distinguish image pull, admission, volume mount, resource, or file permission errors. Do not conclude it is a securityContext error without evidence.

### Step 3 — Test Writing to Both Volumes and Blocking Rootfs

```bash
kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  id
  printf "disk marker\n" > /work/disk/disk-marker
  printf "memory marker\n" > /work/ram/ram-marker
  test -f /work/disk/disk-marker
  test -f /work/ram/ram-marker

  if (printf "must fail\n" > /tmp/rootfs-marker 2>/dev/null); then
    echo "FAIL: root filesystem writable"; exit 1
  fi
  echo "PASS: both emptyDir volumes writable, rootfs read-only"
'
```

**Expected result:** writes succeed to both emptyDirs, but cannot create a file in `/tmp` on the rootfs because no writable volume is mounted there. For real applications needing a writable `/tmp`, attach a bounded emptyDir at `/tmp` instead of disabling `readOnlyRootFilesystem`.

If `/work/disk` or `/work/ram` is not writable, check volume ownership/permissions, `fsGroup`, and admission mutations instead of switching the whole container to root.

### Step 4 — Read Data and System Status

```bash
kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  cat /work/disk/disk-marker
  cat /work/ram/ram-marker
  grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status
'

kubectl -n secure-storage-lab get pod storage-probe \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

**Expected result:** both markers exist before Pod deletion; `CapEff` is reduced per `drop: ALL` and `NoNewPrivs: 1` as supported by the Linux runtime. Do not rely solely on `df -h` to prove `emptyDir.medium: Memory` guarantees no swap writes.

### Step 5 — Delete Pod, Create New Pod with Same Name, Verify Data Loss

```bash
kubectl -n secure-storage-lab delete pod storage-probe \
  --wait=true

kubectl apply -f secure-storage-lab.yaml

kubectl -n secure-storage-lab wait \
  --for=condition=Ready pod/storage-probe --timeout=120s

kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  test ! -e /work/disk/disk-marker
  test ! -e /work/ram/ram-marker
  echo "PASS: both emptyDir volumes reset for a new Pod"
'
```

**This is a new Pod**, even though its display name matches the old Pod. If only a container restarts **inside the same Pod**, emptyDir may remain; these two scenarios must be clearly distinguished when designing application storage.

### Step 6 — Clean Up Lab

```bash
kubectl -n secure-storage-lab delete pod storage-probe \
  --ignore-not-found

# Only delete the namespace if you created it yourself and no
# other shared resources exist:
# kubectl delete namespace secure-storage-lab
```

Record the PASS/FAIL report; **do not** store secret contents in learning evidence. The lab does not test PV/PVC on production storage.

## 12. PVC/CSI: Storing Data That Must Survive Pod Replacement

In Kubernetes, a **PersistentVolumeClaim (PVC)** requests storage resources; the system can provision a PersistentVolume (PV) via a StorageClass and CSI driver. Applications mount a PVC like a volume, but the **backend lifecycle** does not necessarily coincide with the Pod lifecycle.

Example PVC request for a standalone lab, use only if the cluster has a compatible StorageClass and quota permits:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: secure-storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

**Important notes:**

- `ReadWriteOnce (RWO)` is a storage access mode typically allowing one **node** to mount read-write, **not** a guarantee of single-Pod access; multiple Pods on the same node may access it depending on the driver.
- `ReadWriteOncePod (RWOP)` restricts access to a single Pod for supported CSI volumes and compatible versions; in-Pod permissions must still be controlled.
- Access mode is not business-level ACL/authorization and does not replace filesystem permissions.
- `PersistentVolume.reclaimPolicy` determines behavior when a PVC is deleted: typically `Delete` or `Retain` depending on the PV/StorageClass. **Delete** can lead to deleting the storage backend; **Retain** requires a process to manage/delete remaining data.
- Even if a Pod is deleted and the PVC remains, data can still become unavailable if the node/zone/driver/backend fails. Backups/snapshots/replication according to RPO/RTO are needed.
- "Persistent" does not automatically mean **encryption at rest** or **encryption in transit**; inspect StorageClass, CSI driver, KMS keys/permissions, and network protocol.
- Volume filesystems may require `fsGroup` or init permission handling; do not grant namespace-wide permissions or broad host mounts just to handle UIDs.

### 12.1. StorageClass and Data Retention Objects

```text
Pod (can be recreated)
    |
    └─ PVC in namespace
          |
          └─ PV
                |
                └─ CSI / block / file / cloud backend
                      ├─ ACL / filesystem permission
                      ├─ Encryption & KMS
                      ├─ Snapshot / backup
                      └─ Reclaim policy
```

Choose a backend based on required durability and consistency: a database does not only need "the PVC still exists", it also needs filesystem support, application-consistent backups, replication/restore, and DR testing. For many stateless web applications, object storage or managed databases may be more appropriate than volumes shared across Pods.

## 13. `hostPath` in Kubernetes: Bind Mount at the Host Boundary

The following example is **only for reading and risk analysis**, not a recommended manifest to apply:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risky-host-access
spec:
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_DIGEST
      volumeMounts:
        - name: host-config
          mountPath: /host
          readOnly: true
  volumes:
    - name: host-config
      hostPath:
        path: /etc
        type: Directory
```

Even though mounted read-only, the container can still read many sensitive node configuration files if permissions allow. This configuration also **violates Kubernetes Pod Security Standards Restricted**. Do not deploy this example to a real cluster.

### 13.1. What `hostPath` Does Not Guarantee

- Same data on every node; rescheduling a Pod to another node may see different contents or a missing path.
- Default snapshots, encryption, backup, or access audit.
- Host files can be modified by the application if mounted read-write and permitted by the kernel; consequences can spread to other Pods or the host.
- A read-only `hostPath` can still expose host credentials; read-only does not mean isolation.
- Kubelet/CSI/system agents with special needs may use `hostPath`, but must have dedicated namespaces/node pools, approved admission exceptions, and monitoring.

**Preference:** ConfigMap/Secret projection for configuration, PVC/CSI for data, Workload Identity for APIs instead of mounting node cloud credentials. Avoid `hostPath` for regular applications.

## 14. Storage as Part of the Secrets and Access Model

A secret file has at least three protection surfaces:

1. **Provisioning source and control:** who has permission to read the secret from vault/Secret API/identity provider?
2. **Delivery path:** via API, environment, Kubernetes Secret volume, CSI, or tmpfs/agent.
3. **Runtime state during use:** process memory, mounted files, logs/traces, crash dumps, swap, snapshots, and backups.

### 14.1. Kubernetes Secret Is Not Identical to Self-Created tmpfs

Kubernetes Secrets are stored in the Kubernetes API and can persist in etcd. Kubelet typically uses **tmpfs on Linux nodes** for Secret volumes projected into a Pod, to avoid storing Secret volumes on non-volatile storage on the node in standard deployments.

However:

- Does not automatically guarantee data encryption **in etcd** if the cluster has not enabled appropriate encryption at rest.
- Principals with `get/list/watch secrets` via the API can access the data; RBAC and audit must be restricted.
- Secret mounts can be read by any process/container granted the mount and corresponding file permissions.
- Secret changes may be reflected in mounted files after a delay; mounts using `subPath` do not receive automatic updates under normal mechanisms.
- Applications may continue holding old data in memory or connection pools even after the file changes.
- Backups, snapshots, logs, memory dumps, revocation/rotation, and the secret source must be controlled.

**`emptyDir.medium: Memory` is just a temporary filesystem.** It does not inherently have the access controls, versioning lifecycle, and rotation of Kubernetes Secrets or an external secret store.

### 14.2. Docker tmpfs for Holding Short-Lived Credentials

If an application must read credentials from a file, you can attach tmpfs at a dedicated path, let an agent or low-privilege entrypoint write there, and restrict file mode. Still required:

- Obtain credentials via workload identity or a protected channel, not by hard-coding in Dockerfile/CLI command lines.
- Assign proper UID/GID; do not use the lab's `mode=1777` for production credential directories.
- Mount only to containers that genuinely need to read; separate sidecars and host permissions.
- Enforce TTL/rotation, handle reloads, monitor OOM/swap/dumps.
- Do not reuse the same long-lived key across all containers/namespaces.

A static password lasting months is still a **static password**, even if a copy of the file is placed in tmpfs for 10 minutes.

## 15. Read-Only Root Filesystem and Volume Permissions Are Two Separate Layers

In Kubernetes, a baseline for a stateless Linux application:

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: writable-cache
          mountPath: /run/cache
        - name: public-config
          mountPath: /etc/orders/config
          readOnly: true
  volumes:
    - name: writable-cache
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: public-config
      configMap:
        name: orders-public-config
```

**This is an illustrative snippet**, which needs to be integrated into a complete Pod/Deployment with an existing ConfigMap, valid application image digest, resources/limits, probes, and appropriate permissions. If the app needs to write to `/tmp` or `/var/log`, list them explicitly and mount appropriate temporary areas rather than disabling read-only rootfs for the entire container.

### 15.1. What to Verify on the Process

- Actual `id` and UID/GID.
- `/proc/1/status` for `CapEff`, `CapBnd`, and `NoNewPrivs`.
- `mount` or `/proc/self/mountinfo` to inspect mount sources, RO/RW flags, and mount types.
- Use write commands **on a non-sensitive test file** to prove expected paths are blocked or permitted.
- Verify the app actually works under restrictions; avoid creating broad exemptions just because one cache directory was not mounted.

**Do not trust static YAML if admission controllers, CSI drivers, or image startup processes alter behavior.** Inspect the spec accepted by the API server and observe actual process state.

## 16. Resource Limits, Quotas, and DoS Resistance

Data can cause service failures even when it contains no secrets.

| Storage Area | Primary Pressure | What to Monitor |
| --- | --- | --- |
| Container writable layer | Node local/ephemeral storage | Rootfs usage, inodes, I/O, logs, and eviction |
| Disk `emptyDir` | Node ephemeral storage | Volume usage, Pod ephemeral-storage, node pressure |
| Memory `emptyDir` / tmpfs | Pod/container and cgroup memory | Memory usage, OOMKilled, kernel swap config |
| Local Docker named volume | Backend device/driver capacity | Capacity/quota, inodes, I/O errors, and backups |
| Host bind mount | Specific host filesystem | Disk fill, host file integrity, access audit |
| PVC/CSI | Backend storage, quota, IOPS, network | PV fullness, latency, snapshots/backups, and availability |

### 16.1. `sizeLimit` Does Not Replace `resources.limits`

Setting `emptyDir.sizeLimit: 24Mi` does not guarantee the app only uses 24 MiB RAM total. A Pod can contain app memory, tmpfs file data, page cache, and multiple containers. Conversely, a memory limit set too low can cause a process to be OOMKilled when writing to tmpfs before reaching `sizeLimit`.

For disk emptyDir, configure appropriate ephemeral storage limits and note how kubelet measures data, logs, and writable layers depending on node filesystem layout. Do not rely on a single `df -h` inside a container to infer total quota/node capacity.

### 16.2. Preventing Storage Exhaustion

- Reject unbounded uploads; limit file count and cache size.
- Use streaming/object storage for large payloads; do not hold entire payloads in tmpfs.
- Log to stdout/stderr with rotation/centralization policies; avoid huge log files in rootfs.
- Set memory/ephemeral-storage requests/limits and alerts aligned with SLOs.
- Test disk-full, OOM, node pressure, and recovery conditions; do not use real secrets in test data.
- Agree on who is responsible for cleaning up state in named volumes/PVCs after a service is removed.

## 17. Backup, Restore, Encryption, and Proper Data Deletion

### 17.1. "Data Survives" Differs from "Data Is Backed Up"

A named volume or PVC may survive container/Pod deletion, yet data can still be lost due to node/disk failure, operator error, ransomware, storage driver issues, or erroneous reclaim actions. Necessary steps:

1. **Classify data**: stateless cache, business-critical, secrets, forensic evidence.
2. **RPO/RTO** and required consistency type: crash-consistent, filesystem-consistent, or application-consistent (especially databases).
3. **Backup/snapshot** on the right backend; understand object versioning, replica lag, encryption keys, and IAM.
4. **Test restore** into an isolated environment, verifying data and access permissions; do not just look at "backup job succeeded".
5. **Retention and policy-based deletion**: covering originals, snapshots, backups, DR copies, and logs.
6. **Audit actors** performing delete/restore/policy changes; restrict permissions so CI/build jobs cannot delete all storage.

### 17.2. Deleting a File Does Not Delete Every Copy

- Deleting a file in the writable layer may only create a whiteout if the original file is in an image layer; bytes in the image/registry still exist.
- Deleting a file in a volume may not delete backups/snapshots/replicas.
- Deleting a PVC with `Delete` reclaim policy can delete backend storage, but **does not guarantee** cryptographic erasure of all copies and snapshots.
- Unmounting tmpfs ends the access path to data, but should not be claimed as cryptographic erasure across all swap/memory dump configurations.
- If a **secret is exposed**, revoke/rotate the credential and investigate exposure scope; `rm` is only one part of incident response.

### 17.3. Encryption at Rest and in Transit

| Layer | Questions to Check |
| --- | --- |
| Local disk/volume | How is the filesystem/device encrypted and how are keys managed? |
| PV/CSI backend | Does the StorageClass enable encryption with the right KMS key/role/region? |
| NFS/SMB/file volume | Is the network mount encrypted with peer authentication? |
| Object storage | What are the bucket encryption, access policy, versioning, and lifecycle settings? |
| Backup/snapshot | Are they separately encrypted with restore access controls and audit? |
| Kubernetes Secret | How are API/etcd encryption and RBAC configured, and who can access mounted files? |

**Attaching a volume does not automatically enable TLS or encryption.** These questions must be answered with backend configuration documentation and verification results, not based on a name like `secure-volume`.

## 18. Case Study Exercises

### Scenario A — Saving Uploaded Images to `/tmp/uploads`

A web Pod deployed on Kubernetes writes uploaded files to `/tmp/uploads` on the rootfs and is scaled from one Pod to three Pods.

**Assessment:** Files are not shared across Pods, are easily lost on container recreation, and can fill ephemeral storage. For uploads requiring retention, prefer object storage or an appropriately designed PVC/backend; use bounded emptyDir with TTL/quota for temporary upload processing before moving to durable storage.

### Scenario B — Mounting `/var/run/docker.sock:ro` to "Only View Containers"

A CI container does not need full Docker daemon API access, yet mounts the host's Docker socket in read-only mode.

**Assessment:** A read-only mount does not make a Unix socket a read-only API. Communication with the daemon can still occur over the socket if the process is permitted to connect. Avoid mounting the socket, or replace it with an isolated builder or reviewed least-privilege API proxy.

### Scenario C — Using Memory emptyDir for a Production Database

A team puts a database's data directory into `emptyDir.medium: Memory` for high speed, even though the database must survive Pod replacement.

**Assessment:** Wrong lifecycle. Memory emptyDir is lost when the Pod is deleted; it also pushes data into memory and increases OOM risk. A PVC/managed database with replication and verified backup/restore is needed.

### Scenario D — "Removing a Secret from an Image" with `RUN rm`

A Dockerfile uses `COPY prod.key /tmp/prod.key`, runs the build, and then `RUN rm /tmp/prod.key`. The team claims the final image has no secrets.

**Assessment:** The secret can still remain in published lower layers/cache; deleting in a later layer does not erase bytes in an earlier layer. Rotate the secret, fix the pipeline to use secret mounts, rebuild cleanly, and handle affected images/registries/caches per procedure.

### Scenario E — Assuming Having a PVC Guarantees Safety

A StatefulSet uses dynamic PVCs without knowing the StorageClass, KMS permissions, reclaim policy, or backup schedule. A reviewer approves because "PVCs are persistent".

**Assessment:** Insufficient. A PVC specifies storage requirements and lifecycle, not encryption, HA, backups, RPO/RTO, or filesystem permissions.

### Scenario F — ConfigMap Containing a Password

A database password is placed in a ConfigMap mounted read-only and is therefore considered a safe secret.

**Assessment:** Incorrect. ConfigMaps are not secret stores; a read-only mount only restricts writes via the mount, not read access to the value. Use a permission-scoped Secret/external secret store, rotate credentials, and prevent log exposure.

### Scenario G — Assuming tmpfs Can Store Everything

An application writes 2 GiB of cache into tmpfs on a Pod limited to 512 MiB RAM, then OOMs.

**Assessment:** Memory tmpfs consumes real resources. Set sizeLimit/memory limits based on workload, avoid oversized caches in RAM, monitor OOMs, and use disk-backed/cache backends where appropriate.

### Scenario H — Deleting a Pod and Assuming All Data Is Erased

A Pod has a Secret volume, a PVC, a memory emptyDir, and uploaded files in the writable layer. The team deletes the Pod and concludes all data has been erased.

**Assessment:** False for PVCs/backups, and potentially false for data already written to logs/memory/caches/nodes. Inventory each storage location, access scope, and copies; follow appropriate revocation/retention/deletion procedures.

## 19. Sample Pre-Deployment Storage Selection Runbook

A practical review workflow:

1. **Inventory paths**: for each directory the app writes to, record contents, expected size, owner, and TTL.
2. **Define lifecycle**: must it survive process/container restart, Pod replacement, node outage, or cluster disaster?
3. **Identify trust boundaries**: who has permission to mount, read, modify, snapshot, delete, and restore?
4. **Choose primitives**:
   - small, non-sensitive ephemeral: disk emptyDir/cache with quota;
   - temporary memory: memory emptyDir/tmpfs with size/memory limits;
   - state requiring retention: PVC/CSI or managed storage;
   - static config: image/read-only ConfigMap mount;
   - secrets: workload identity + secret store/projection, verify permissions;
   - host data: avoid bind/hostPath if another option exists.
5. **Reduce write privileges**: read-only rootfs, drop capabilities, NNP, non-root UID; mount RW only on required paths.
6. **Verify actual runtime**: Pod spec, mount flags, file modes, UID, quotas, write/read failures, and negative tests.
7. **Establish backup/restore**: for long-lived state, verify encryption, RPO/RTO, retention, and reclaim.
8. **Set metrics/alerts**: capacity, inodes, I/O, RAM, ephemeral storage, OOM, backup failures.
9. **Manage changes**: StorageClass/CSI upgrades, volume expansion, node pool migration, key rotation, app version changes.
10. **Practice deletion/recovery**: all exercises must run in approved labs/replicas, never testing against production state.

### 19.1. One-Page Decision Matrix

| Question | If **Yes** | If **No** |
| --- | --- | --- |
| Must data survive Pod replacement? | PVC/managed DB/object storage | emptyDir/tmpfs may fit |
| Is the data a secret? | Secret manager, restrict mount/permissions, rotate | ConfigMap/ordinary volume if suitable |
| Does data need multi-Pod access? | Backend/CSI supporting sharing and concurrency | Can use emptyDir within a Pod |
| Is data only a small cache? | Disk/memory emptyDir with quota | Review state retention/backup |
| Does the container need to modify rootfs? | Check if writable directory can be split into a volume | Enable read-only rootfs |
| Is `hostPath` requested? | Security review, node scope, admission exception | Do not mount host filesystem |
| Must it recover after node/zone failure? | Backups/replication/DR tests | Ephemeral resources may be acceptable |

## 20. Production Readiness Checklist

### Classification and Selection

- [ ] Every directory written by the application is classified (cache, state, secret, log, upload).
- [ ] No critical persistent data is stored in the container writable layer or emptyDir.
- [ ] Named volumes/PVCs have clear owner, quota, lifecycle, and deprovisioning procedures.
- [ ] `hostPath` is not treated as a PVC; restricted via admission/policy and review.
- [ ] `tmpfs` is not used for oversized caches or data required after Pod replacement.
- [ ] Differences between Docker container restart, recreate, and Kubernetes container restart/Pod recreation are understood.
- [ ] Copy-up/whiteout behavior is checked and it is understood that deleting an image file does not erase secrets from lower layers.

### Permissions and Isolation

- [ ] Read-only rootfs on compatible workloads; writable mounts only on required paths.
- [ ] Pods/containers run non-root, drop capabilities, enable no_new_privs, and appropriate seccomp.
- [ ] Bind mounts/volumes are read-only when writes are unnecessary; Secrets mounted only to containers that need them.
- [ ] Docker/CRI sockets or host credentials are not mounted into regular workloads.
- [ ] UID/GID, fsGroup, file modes, SELinux/LSM, and CSI mount policies are verified in practice.
- [ ] Negative tests have been run on paths disallowed for writing/reading.
- [ ] Kubernetes Restricted admission is enforced per namespace; not just warning labels.

### Data and Lifecycle

- [ ] Appropriate memory/ephemeral-storage requests/limits and emptyDir sizeLimit are set.
- [ ] Storage backend, encryption, KMS, access permissions, and audit are verified.
- [ ] Backups/snapshots/replicas and **restore tests** meet required RPO/RTO.
- [ ] PVC/PV reclaim policy is documented before deleting namespaces/applications.
- [ ] Plans exist to delete data across volumes, snapshots, backups, node caches, and logs per retention.
- [ ] Secrets do not appear in image layers, CI caches, Dockerfiles, logs, or ConfigMaps.
- [ ] Secret exposure incident handling includes revoke/rotate, not just file deletion.
- [ ] Monitoring for space, inodes, OOM, PVC mount failures, and backup failures is enabled.

## 21. Self-Check Questions

1. Why do files modified in a container's writable layer not become new data in the base image?
2. When running `docker rm` on a container, is a named volume deleted by default?
3. Do two containers using the same image automatically share files written in `/tmp`?
4. What is the fundamental difference between a named volume and a bind mount regarding who specifies the storage path?
5. Why can mounting the Docker socket in read-only mode still be dangerous?
6. Is `tmpfs` always storage that "never touches disk" and is automatically encrypted?
7. Does a Kubernetes disk `emptyDir` retain data when a container restarts within the same Pod? When the Pod is deleted?
8. Is PVC `ReadWriteOnce` an ACL forbidding all other Pods from access?
9. Does `readOnlyRootFilesystem: true` automatically make all volume mounts read-only?
10. Why does deleting a secret in a later Dockerfile layer not reliably remove the secret from the image?
11. A Pod using memory emptyDir gets OOMKilled; which limits should be inspected?
12. If a PVC has reclaim policy `Retain`, who is responsible for cleaning up old data according to policy?

**Hints:** (1) writable layer is per-container; (2) no, named volumes have an independent lifecycle; (3) no; (4) Docker/driver vs. host path specified by the operator; (5) the socket is a channel to call the runtime API; (6) no, swap/dumps must be considered and there is no default encryption; (7) generally yes across container restarts, lost when the Pod is deleted; (8) no; (9) no; (10) bytes still remain in lower layers/cache; (11) memory limit, tmpfs sizeLimit, app memory, and node pressure; (12) PV/backend management process per owner/StorageClass/reclaim plan.

## 22. Reference Documentation for Implementation

- [Docker: Storage overview](https://docs.docker.com/engine/storage/) — container writable layer, storage drivers, volumes, and bind mounts.
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/) — named/anonymous volumes, propagation, `volume-nocopy`, and lifecycle.
- [Docker: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — host paths, mount permissions, read-only, and limitations.
- [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — Linux tmpfs, memory, and potential swap involvement.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — emptyDir, hostPath, projected volumes, and volumeMounts.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, access modes, reclaim policies.
- [Kubernetes: Local ephemeral storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — requests/limits and eviction.
- [Kubernetes: Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root UID, fsGroup, readOnlyRootFilesystem.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted level and hostPath limits.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volumes, API permissions, rotation, and storage implications.

Specific mechanisms vary by Docker/CRI, kernel, StorageClass, CSI driver, and operating system. In real deployments, verify **version-exact** documentation and behavior on the target nodes/backends.

## 23. Key Takeaways

The **writable layer** is a container-specific writable area, convenient for temporary data but not guaranteed durable. **Docker volumes** decouple state from containers and require ownership/backup/encryption management. **Bind mounts** bring host paths into containers and therefore carry host boundary crossing risks, even when read-only. **tmpfs** is a memory-backed area suitable for small temporary files, but is not auto-encrypted, not durable, and subject to RAM/swap limits. In Kubernetes, clearly separate **Pod-lifecycle `emptyDir`**, **PVC/CSI for retained data**, and **`hostPath` as a sensitive exception**. Combine storage choices with read-only rootfs, non-root, permissions, secret management, quotas, backup/restore, and lifecycle testing to protect data when containers fail, are replaced, or are compromised.
