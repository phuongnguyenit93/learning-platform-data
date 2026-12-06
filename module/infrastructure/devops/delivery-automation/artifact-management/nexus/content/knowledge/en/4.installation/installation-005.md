# Mounting Persistent Storage and Configuring Directory Permissions

> **Chapter:** Installation  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage and distribute artifacts in build/release pipelines, including Maven, npm, Docker, hosted/proxy/group repositories, CI/CD, access control, retention, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why Nexus Repository requires **persistent** storage and identify the exact data directories that must survive restarts or container replacements.
2. Mount a Docker **named volume**, **bind mount**, or Kubernetes **PersistentVolumeClaim (PVC)** at the appropriate data path.
3. Identify the OS account running Nexus, verify **UID/GID** and read/write/traverse directory permissions, and resolve **Permission denied** errors following least-privilege principles.
4. Verify that data persists across service restarts/recreations and distinguish volume mounting from a **backup/restore** strategy.
5. Recognize filesystem, SELinux, capacity, and concurrent-write issues and their impact on published artifacts.

## 1. Why Is Persistent Storage Required?

Nexus Repository sits between **artifact-producing pipelines** and **artifact-consuming tools**. For example, CI publishes JARs to a Maven hosted repository, pushes packages to an npm hosted repository, or pushes Docker images to a Docker hosted registry. Downstream pipelines then pull those artifacts for builds or deployments.

Nexus must persist several kinds of state:

- **Artifact payloads**: JARs, POMs, npm tarballs, Docker image layers/manifests, and other assets.
- **Metadata and administrative state**: repository definitions, configs, users/roles, component and asset records, depending on Nexus version architecture.
- **Blob store data**: binary blobs backing artifact storage.
- **Operational data**: logs, runtime configs, and product state files stored in the data directory.

If you run Nexus in a container using only the container's internal writable layer, deleting or recreating the container can destroy that data. The Docker image **is the software**, while persistent storage holds **the system state**. A named volume or PVC with a lifecycle independent of the container or Pod preserves storage across service replacements.

### Persistence Is Not Backup

| Measure | What It Protects Against | Limitation |
| --- | --- | --- |
| Docker named volume / bind mount | Container recreation while volume and data remain intact | Does not protect against accidental deletion, disk failure, or metadata corruption |
| Kubernetes PVC and PersistentVolume | Pod replacement while claim and storage persist | Depends on reclaim policy, storage provider, and administrative actions |
| Consistent snapshot/backup and restore drills | Recovering from lost or corrupted data within backup scope | Must include both metadata/database and blobs; requires restore testing |
| Vendor-supported replication/HA | Reducing downtime if one component fails | Does not replace backups; requires matching architecture, license, and config |

**Lesson goal:** keep Nexus data intact across deployment lifecycles while ensuring the Nexus process accesses that data safely.

## 2. Identify the Exact Data Directory Before Mounting a Volume

The path to mount depends on the deployment method. Never rely on a folder name you picked while overlooking the path the application actually uses.

| Deployment Method | Key Path | Verification Point |
| --- | --- | --- |
| **Official container image** `sonatype/nexus3` | **`/nexus-data`** inside the container | Mount the volume directly at `/nexus-data` and verify process user permissions |
| **Native Nexus install on Linux/VM** | Configured **Nexus data/work directory** for that version | Check active runtime config, e.g., JVM `-Dkaraf.data`; do not confuse with the executable directory |
| **Kubernetes using container image** | **`/nexus-data`** inside the container | Mount the PVC at `/nexus-data` and ensure Pod permissions on the volume |
| **Separate file/blob store layout** | May use paths outside `/nexus-data` | Locate every blob storage path; mount/back up each required area |

In many Docker-based Nexus Repository 3 setups, `/nexus-data` stores most application data, including default file blob stores. However, if your deployment uses an **external database** (such as PostgreSQL where supported by version/architecture) or an **external blob store** (such as object storage where supported), those components have independent lifecycles and backup procedures. **Mounting `/nexus-data` does not automatically persist data stored outside it.**

A common mistake is mounting onto `/opt/sonatype/nexus` or the program installation directory. That does not persist `/nexus-data` and can even shadow the application binaries inside the image.

~~~mermaid
flowchart TD
    A["Docker image: Nexus software"] --> C["Running container"]
    B["Persistent volume / host disk"] -->|mounted at /nexus-data| C
    C --> D["Nexus: config, metadata, and default blob store"]
    D --> E["CI publishes JAR / npm package / Docker image"]
    F["New container after upgrade"] -->|reuses same volume| B
~~~

The diagram shows **data** being reused across container replacements. When upgrading Nexus versions, review compatibility and upgrade procedures for the target release before letting the new version open existing data.

## 3. Directory Permissions: Identify the Exact User Running Nexus

On Linux, filesystem access is enforced via **owner UID**, **group GID**, and file/directory mode bits. The username shown inside a container may differ from any name on the host, because the kernel evaluates numeric **UID/GID** (alongside user namespaces, ACLs, and OS security policies).

A process creating files inside `/nexus-data` needs:

- **Traverse** permission (`x`) on every parent directory in the path.
- **Write and traverse** permission (`wx`) on the target directory.
- Read/write access on existing data files via owner, group, other, or ACLs.
- No blocks from read-only mounts, SELinux/AppArmor, quotas, or storage backend restrictions.

Common permission modes:

| Mode | Meaning | When Appropriate |
| --- | --- | --- |
| `750` on directories | Owner `rwx`, group `r-x`, others none | Data directories written primarily by the service user |
| `770` on directories | Owner and group both have `rwx` | Only when workflows genuinely require a trusted shared group |
| `640` on files | Owner `rw`, group `r`, others none | Sensitive data/config files requiring restricted read access |
| `777` on directories | Everyone can read, write, and traverse | **Never use** as a fix for permission errors |

**Never run Nexus as root just to bypass mount errors.** First verify the UID/GID used by your image or process. Some `sonatype/nexus3` images run as a non-privileged user with UID **200**, but **check the exact image tag you deploy**; do not assume 200 applies universally across every version, platform, or runtime configuration.

Inspect UID/GID before launching (e.g., after pulling an approved image):

~~~bash
# Replace <verified-tag> with the team-approved image tag.
NEXUS_IMAGE='sonatype/nexus3:<verified-tag>'
docker pull "$NEXUS_IMAGE"

# Display the default UID/GID inside the image.
docker run --rm --entrypoint id "$NEXUS_IMAGE"
~~~

If the container is already running, check with:

~~~bash
docker exec nexus id
docker exec nexus sh -c 'ls -ldn /nexus-data && test -w /nexus-data'
~~~

`ls -ldn` prints numeric owner/group IDs. If `id` reports UID 200 while the host directory is owned by root with mode `750`, UID 200 cannot create files. Inspect actual ownership before making changes.

**Note:** In rootless Docker, Docker user namespaces, or Kubernetes with custom UIDs, the in-container UID may map to a different host UID. In those setups, do not blindly run `chown 200:200` on the host; align ownership with your actual UID mapping and storage backend.

## 4. Method 1: Docker Named Volume — A Simple Starting Point

**Named volumes** are managed by Docker and work well when you do not need a specific host path. On Linux hosts and Docker Desktop, they also avoid many permission-mapping quirks seen with Windows/macOS bind mounts.

### 4.1. Create the volume and start Nexus

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<verified-tag>'
docker volume create nexus-data

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"
~~~

Replace `<verified-tag>` with a **real, tested tag** before running. Never use an unverified tag to upgrade an environment holding important data.

Options explained:

- `source=nexus-data`: name of the persistent data volume.
- `target=/nexus-data`: data directory inside the container.
- `-p 8081:8081`: publishes the default admin UI port in this example.
- `--restart unless-stopped`: lets Docker restart the container per policy; does not replace backups.

On initial startup, Nexus may need time to initialize and generate baseline data. Read logs if the service is not immediately ready rather than assuming port mapping equals application readiness.

### 4.2. Verify volume mount and write access

~~~bash
docker inspect nexus --format '{{json .Mounts}}'
docker logs --tail 100 nexus
docker exec nexus sh -c 'id && ls -ldn /nexus-data'
docker exec nexus sh -c 'touch /nexus-data/.write-check && rm /nexus-data/.write-check'
~~~

Expected output: mount info shows volume `nexus-data` mapped to `/nexus-data`, and the file create/delete test succeeds without `Permission denied`. If the container fails to start, `docker exec` will fail too; check `docker logs` and `docker ps -a` first.

### 4.3. Verify data survives container recreation

In a practice environment with a verified working service:

~~~bash
docker exec nexus sh -c 'printf "persistent-volume-ok\n" > /nexus-data/.persist-check'
docker stop nexus
docker rm nexus

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"

docker exec nexus sh -c 'cat /nexus-data/.persist-check'
docker exec nexus sh -c 'rm /nexus-data/.persist-check'
~~~

Reading back `persistent-volume-ok` proves the volume persisted across container removal and recreation. **This is a storage-layer check**, not a substitute for verifying that repositories, metadata, and artifacts work properly. In real setups, create a test repository/package, publish, and download via the Nexus endpoint to verify the application flow.

**Never run `docker volume rm nexus-data` or `docker compose down -v` on data you want to keep.** Those commands can delete the volume. Removing the container via `docker rm` in the example is intentional, performed after stopping the container while leaving the named volume untouched.

## 5. Method 2: Docker Bind Mount — Choosing a Directory on a Linux Host

A **bind mount** is useful when operations want explicit control over where data lives on the host—such as `/srv/nexus/data`—for disk provisioning, mount-point management, and enterprise backup agents.

### 5.1. Prepare the disk and directory

On the Linux host, inspect the filesystem and mount point first:

~~~bash
df -h /srv
df -i /srv
mount | grep /srv
~~~

Empty output from `mount | grep /srv` is not necessarily an error: `/srv` may simply live on the root filesystem. What matters is confirming the target partition has sufficient **disk space** and **inodes**, and that the filesystem supports required writes, file locking, and durability. Network storage (such as NFS) must be checked against Nexus version support docs, file locking behavior, permissions, and I/O latency; never assume all network mounts are safe.

Assuming `id` in Section 3 showed Nexus runs with **UID=200** and **GID=200**, create a **new, empty** directory as follows:

~~~bash
sudo install -d -o 200 -g 200 -m 0750 /srv/nexus/data
ls -ldn /srv/nexus/data
~~~

**200:200 is only an example matching verified output.** Replace it with the actual UID/GID if different. `install -d` works cleanly when initializing an empty directory. For an existing volume with data, inspect current state and take backups before changing owner or mode; avoid running `chown -R` across a massive data tree without assessing impact.

### 5.2. Attach the bind mount

~~~bash
NEXUS_IMAGE='sonatype/nexus3:<verified-tag>'

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  --mount type=bind,source=/srv/nexus/data,target=/nexus-data \
  "$NEXUS_IMAGE"
~~~

This assumes no other container named `nexus` already exists. Docker does not automatically create missing host directories with `--mount type=bind`; create and verify them beforehand. Because a bind mount **shadows whatever existed inside the container at that mount point**, never mount an empty directory over an existing data directory without a proper migration plan.

### 5.3. Hosts with SELinux

On Linux hosts with SELinux enforcing, even matching UID/GID permissions can be denied due to **security labels**. Inspect audit logs to confirm the cause. When aligned with system policy and only a single container accesses the directory, Docker supports the `:Z` label option with `-v`:

~~~bash
docker run -d \
  --name nexus \
  -p 8081:8081 \
  -v /srv/nexus/data:/nexus-data:Z \
  "$NEXUS_IMAGE"
~~~

The `:Z` flag **relabels SELinux contexts** on the host directory and its contents. Apply it only to a dedicated Nexus directory after confirming impact; never apply it carelessly to a directory shared with other applications. Where multiple containers must share storage, follow supported labeling policies. Never disable SELinux system-wide as a default troubleshooting step.

### 5.4. Docker Compose

The Compose example below decouples container lifecycle from a persistent named volume:

~~~yaml
services:
  nexus:
    image: sonatype/nexus3:VERIFIED_TAG
    container_name: nexus
    restart: unless-stopped
    ports:
      - "8081:8081"
    volumes:
      - nexus_data:/nexus-data

volumes:
  nexus_data:
~~~

Replace `VERIFIED_TAG` with a verified image tag, then run:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 nexus
~~~

`docker compose down` normally retains named volumes, whereas `docker compose down -v` deletes Compose-managed volumes. Across multiple environments/project names, Compose may prefix volume names; verify exact names using `docker volume ls` or `docker inspect` before backing up or restoring.

## 6. Method 3: Kubernetes PersistentVolumeClaim (PVC)

In Kubernetes, a container's writable filesystem is tied to the Pod lifecycle. A **PersistentVolumeClaim** requests storage from a PersistentVolume provisioned by a StorageClass or administrator. The Pod then mounts that claim at **`/nexus-data`**.

The starter example below illustrates **a single replica** using a PVC; customize values for your cluster:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: nexus-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block  # Replace with an actual StorageClass in your cluster
  resources:
    requests:
      storage: 50Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nexus
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: nexus
  template:
    metadata:
      labels:
        app: nexus
    spec:
      securityContext:
        fsGroup: 200  # Example: verify matching GID for your image and volume
      containers:
        - name: nexus
          image: sonatype/nexus3:VERIFIED_TAG
          ports:
            - containerPort: 8081
          volumeMounts:
            - name: nexus-data
              mountPath: /nexus-data
      volumes:
        - name: nexus-data
          persistentVolumeClaim:
            claimName: nexus-data
~~~

**Adjust before applying:**

- `fast-block`, `50Gi`, image tag, and `fsGroup: 200` are **example values**; replace them with verified cluster StorageClass, size, tag, and GID values.
- `ReadWriteOnce` typically fits single-node block disks for single-instance deployments. It **does not mean multiple Pods on the same node cannot write simultaneously**. Using one replica with `Recreate` prevents a rolling update from starting a second Nexus Pod against the same data directory. Never scale Nexus to multiple replicas sharing data without a Sonatype-supported HA architecture.
- `fsGroup` asks Kubernetes/the storage provider to apply group ownership on the volume, but actual behavior depends on the CSI driver, filesystem, pre-existing files, and cluster policy. `fsGroup` does not always fix directories owned by another UID, broken ACLs, or NFS root-squash.
- If the cluster enforces `runAsUser`/`runAsGroup`, align them with the image and data ownership. Security policies may require pre-provisioning permissions or a controlled permission-init step.
- This manifest focuses on storage; production also needs a Service/Ingress, TLS, secrets management, resource requests/limits, tuned health probes, monitoring, backups, and upgrade policies.

Verify the claim and mount with:

~~~bash
kubectl get pvc nexus-data
kubectl describe pvc nexus-data
kubectl get pods -l app=nexus
kubectl exec deploy/nexus -- id
kubectl exec deploy/nexus -- sh -c 'ls -ldn /nexus-data && test -w /nexus-data'
~~~

If the PVC stays `Pending`, inspect StorageClass, quotas, topology, bind mode, and PVC/Pod events before adjusting container permissions.

**Never use `emptyDir` for data that must survive Pod replacements.** `emptyDir` is bound to Pod lifetime and is lost when the Pod is deleted from a node.

## 7. Native Linux or VM Installations

When Nexus runs as an OS service rather than a container, the standard layout separates:

1. **Program directory:** application executables and libraries for the Nexus release.
2. **Data/work directory:** long-lived Nexus state.
3. **Filesystem/partition:** dedicated persistent mount for the data directory, mounted at boot with adequate space and I/O.

No single native path fits every release or package format. Inspect the active instance configuration (such as `-Dkaraf.data` in JVM options where applicable) and the service account identity.

For example, if an administrator configures the data directory at `/srv/nexus/data` and runs the service as user/group `nexus`, prepare a fresh directory with:

~~~bash
sudo install -d -o nexus -g nexus -m 0750 /srv/nexus/data
sudo -u nexus test -w /srv/nexus/data
~~~

Configure the data directory path per **documentation for your exact Nexus version and deployment method**, add mount dependencies to the service if needed, and start Nexus under the dedicated account. Avoid temporary partitions or filesystems not auto-mounted at boot. The data path must exist and be mounted **before the service starts**; if the mount fails and the app creates an empty directory on the root drive, operators can mistake it for missing repositories.

For systemd-managed services, configure appropriate mount dependencies (such as `RequiresMountsFor=/srv/nexus/data` in the unit or an operations-managed drop-in), matching your actual unit name and mount layout.

## 8. End-to-End Verification After Mounting Storage

A `touch` check only proves the process **can create a file**. A valid Nexus test must verify the full artifact lifecycle.

### 8.1. Filesystem-level checks

~~~bash
docker exec nexus sh -c 'id; ls -ldn /nexus-data'
docker exec nexus sh -c 'echo ok > /nexus-data/.rw-smoke && cat /nexus-data/.rw-smoke && rm /nexus-data/.rw-smoke'
docker inspect nexus --format '{{json .Mounts}}'
~~~

Confirm there are no write errors, the mount target is correct, and data lands on the intended filesystem. Beyond `rwx` permissions, monitor `df -h` and `df -i` to catch space or inode exhaustion.

### 8.2. Nexus-level checks

In a test environment:

1. Start Nexus, check service health, and log in with an authorized account.
2. Create a **test hosted repository** in a covered format (e.g., Maven hosted) or use an existing lab repository.
3. Publish a small artifact with a distinct coordinate and version, e.g., `com.example.lab:volume-check:1.0.0`.
4. From another client, download the artifact via the Nexus endpoint and verify checksum/content.
5. Restart the service; for containers, remove and recreate the container **while keeping the volume**.
6. Verify the repository, metadata, and artifact remain intact, then download the same version again.
7. Clean up the test artifact via supported UI/API workflows—never bulk-delete data directory contents via OS shell commands.

**Pass criterion:** no permission errors occur, data survives the tested deployment lifecycle, and artifacts publish and download identically before and after restarts.

### 8.3. Monitoring and operational checks

Set alerts at minimum for:

- Remaining disk space and free inodes on filesystems holding Nexus data and blob stores.
- Mount health, I/O errors, latency, and storage access permissions.
- Nexus service/pod health, database/blob store error logs, and upload/download failure rates.
- Storage growth driven by Maven snapshots, proxy caches, npm packages, and Docker images.
- Backup job status, age of latest backup, and restore drill results.

Creating a persistent volume is only the **first step** of data lifecycle management; controlled cleanup and retention policies are still necessary to keep storage from growing unbounded.

## 9. Common Issues and Troubleshooting

| Symptom | Possible Causes | Verification and Remediation |
| --- | --- | --- |
| `Permission denied` on startup | Wrong UID/GID, mode/ACL, or missing traverse bit on parent directory | Inspect `id` inside container, `ls -ldn` on all path segments; fix ownership/ACLs narrowly |
| UID/GID match yet writes are blocked | SELinux/AppArmor, rootless user mapping, storage policy | Inspect audit logs, labels, UID maps, and runtime policy; never open `777` |
| `Read-only file system` | Read-only mount, underlying storage fault, or Pod `readOnly` mount | Inspect mount flags, device health, kernel/CSI events |
| `No space left on device` | Disk space or inodes exhausted | Check `df -h`, `df -i`, blob store usage, cleanup/retention, volume expansion |
| Recreated container shows no repositories | New container mounted wrong volume, wrong data path, new volume, or previous data was in writable layer | Compare `docker inspect` mounts, volume names, actual paths; do not publish into an empty accidental volume |
| PVC `Pending` | Missing StorageClass, insufficient quota, topology/scheduling, or unprovisioned PV | `kubectl describe pvc` and cluster events; adjust storage allocation |
| Pod restarts repeatedly | Permission failure, disk I/O, data lock, config or resource error | Check `kubectl logs`, `describe pod`, filesystem status, runtime config |
| Nexus reports DB/blob errors with two instances | Two processes writing to the same data directory outside supported HA | Stop extra process, inspect locks, recover properly; design HA per product docs |
| Slow or confusing permissions on Windows/macOS bind mounts | Docker Desktop/VM filesystem sync and permission translation | Prefer named volumes for Linux containers; check filesystem behavior and backup strategy |

**Pragmatic investigation workflow:**

1. Capture the exact error from Nexus and container/Pod logs; determine whether it happens at startup, publish, or download.
2. Confirm the active data directory and mount source/target: is the service mounted on the original volume?
3. Inspect `id`, numeric owner/group, mode, ACLs, and traverse rights along the full path.
4. Check filesystem health, space/inodes, SELinux, storage backend, and any concurrent processes.
5. After fixing the root cause, run `touch` + publish/download + restart tests. Document permission or storage changes for reproducibility.

Never manually delete or edit blob, database, or metadata files as a "quick fix" for storage errors. An internal file that looks unused may still be referenced by Nexus.

## 10. Data Migration, Backup, and Upgrades

Moving from a writable layer to a new volume, migrating a bind mount to a new disk, or upgrading Nexus all involve stateful data. Recommended sequence:

1. **Inventory:** identify active data directory, file vs. external blob store, embedded vs. external database, Nexus version/edition, total size, and UID/GID.
2. **Schedule write quiescence:** pause publishing pipelines and prepare a maintenance window; never let two non-HA Nexus instances open the same data directory.
3. **Take a consistent backup:** follow the supported backup/snapshot procedure for your running version, covering both data and metadata/database. Coordinate consistency across external DBs or external blob stores.
4. **Prepare target storage:** filesystem, capacity, inodes, permissions, security labels, mount options, and monitoring.
5. **Copy/restore data:** follow an order safe for service state; preserve owner, group, mode, and extended attributes. Avoid live shell copies while Nexus is writing unless using an application-consistent snapshot method.
6. **Mount the exact path and start one instance:** verify logs, repositories, permissions, and data integrity.
7. **Verify publish/download and rollback:** test retrieving an existing artifact; retain the rollback path to the prior version before schema changes or version upgrades.

For example, suppose a system hosts Maven releases, internal npm packages, and Docker deployment images. Copying only the blob store without the database/metadata yields binaries that repositories cannot map back to components and versions. Therefore, **consistent backups and restore drills** matter far more than simply verifying a mount directory still exists.

Administrative risks to avoid:

- Deleting a Docker volume/PVC/PV without verifying backups and confirming it is unused.
- Running indiscriminate `chown -R` or `chmod -R` across a live production data tree.
- Sharing a single volume across multiple independent Nexus instances.
- Starting Nexus before the data drive is actually mounted.
- Upgrading the image without verifying database migrations, data compatibility, and rollback plans.

## 11. Practice Lab: Persistent Volume for an Artifact Server

**Scenario:** You are deploying Nexus for a CI team. Maven pipelines will publish release JARs, npm will pull internal packages, and the Docker registry will store deployment images. Data must survive container deletion and recreation.

**Tasks:**

1. Choose a Docker named volume or bind mount; document the rationale and container data directory path.
2. Check the UID/GID using `id` on the exact image tag. If using a bind mount, create the host directory and grant permissions to that verified account.
3. Run Nexus with the volume at `/nexus-data`, then check logs and file creation permissions.
4. Create a test hosted repository, publish an artifact, and download it back.
5. Stop, remove, and recreate the **container** with the **same volume** and **same image version**; verify the artifact and repository config remain intact.
6. Document a backup/restore plan covering both metadata/database and blob stores, along with disk-full warning indicators.

**Self-assessment questions:**

- Why does successful mapping of port `8081` not prove Nexus can persist data?
- Why can `/srv/nexus/data` owned by `root` with mode `750` prevent an unprivileged container user from starting?
- If `touch /nexus-data/.test` succeeds yet repositories vanish after a restart, what should you inspect next?
- Why does a `ReadWriteOnce` PVC not guarantee it is safe to run multiple Nexus instances simultaneously?
- Why must both metadata/database and blob stores be verified together during backups?

## 12. Key Takeaways

- For the official Nexus Repository 3 container image, **`/nexus-data`** is the key data path to mount on persistent storage. For other deployment types, verify the actual active data directory.
- **Named volumes** are convenient in Docker; **bind mounts** give explicit host path control; **PVCs** preserve data across Kubernetes Pod lifecycles.
- **Filesystem permissions** depend on UID/GID, parent directory traversal, mode/ACLs, UID mapping, and policies like SELinux. Use least-privilege accounts; never fix errors with `chmod 777`.
- **Run only one instance per data directory** in single-instance setups; scale across nodes only using a vendor-supported HA architecture.
- **A successful mount is not enough:** verify write access, publish/download flows, data survival across restarts, and consistent **backup/restore** capability.
