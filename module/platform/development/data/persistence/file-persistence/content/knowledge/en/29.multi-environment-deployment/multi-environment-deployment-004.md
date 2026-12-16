# Storing Data in Containers and Identifying Where Data Lives

A Java application can write successfully to **data/store.bin** inside a container and still lose its data when the container is removed and recreated. The path inside a container only tells you where the process sees the file; it does not tell you whether the bytes reside in the container's writable layer, a bind mount, a named volume, `tmpfs`, a Kubernetes `emptyDir`, or a `PersistentVolume`.

For data to survive restarts, recreations, rescheduling, or environment changes, you must trace the full path from the pathname opened by the application down to the actual backing storage and understand that storage's lifecycle. You need to know who owns the volume, which operations can delete it, which instances are allowed to write to it, where backups live, and how restoration works across node transitions.

This lesson explains how to store file data in Docker and Kubernetes, distinguish the container filesystem from persistent storage, verify mounts and store identities, manage permissions, deploy across environments, back up/restore, and test durability across container lifecycles.

## 1. The Path Inside a Container Does Not Reveal Durability

An application may be configured with:

~~~text
/var/lib/file-store
~~~

This path can point to many types of storage:

| Storage location | Survives container restart? | Survives container/Pod deletion? |
|---|---|---|
| Container writable layer | Yes when restarting the same container object | Not guaranteed across container recreation/removal |
| Docker bind mount | Yes, tied to host path lifecycle | Yes, unless the host path is deleted or host is lost |
| Docker named volume | Yes, independent of writable layer | Usually survives recreation; can still be deleted/pruned |
| `tmpfs` | No persistence guarantee | No |
| Kubernetes `emptyDir` | Survives container restarts within the same Pod | Does not survive Pod deletion |
| Kubernetes PVC/PV | Per storage backend and reclaim policy | Designed to exist independently of Pod; still depends on policy and backend |

Do not judge durability simply by creating a file, reading it back successfully, or seeing that a directory exists. Determine the mount type, volume identity, and platform-managed lifecycle.

## 2. Container Writable Layer

Container images typically consist of read-only layers; when a container runs, the runtime provides a writable layer for container changes. Files created at unmounted paths may reside in this layer.

~~~text
Container
  /app
  /var/lib/file-store
       |
       v
  container writable layer
       |
       v
  runtime storage driver
~~~

Writability does not mean persistence. If a container is removed and a new container is created from the same image, the old writable layer does not automatically follow the new container. Therefore, database files, journals, snapshots, manifests, and lock metadata must reside in a storage mount with a defined lifecycle.

The writable layer is suitable for temporary files, rebuildable caches, or data scoped solely to a single container instance. Do not use it as the sole location for recoverable business data.

## 3. Bind Mounts

A bind mount maps a specific host path to a path inside the container:

~~~text
Host
  /srv/app-data/file-store
           |
           | bind mount
           v
Container
  /var/lib/file-store
~~~

Bytes are stored at the host path. The container can be recreated while data remains intact as long as the host path remains intact and is remounted properly.

Bind mounts are useful when:

- You need direct control over where data resides on the host.
- Host-level backup/monitoring procedures exist.
- Data must be shared with a managed host process.
- You want to use pre-provisioned storage.

Risks:

- Wrong or missing host path.
- Container is scheduled onto another host where that path has no data.
- Incompatible owner/UID/GID or ACLs.
- Mount target shadows content baked into the image.
- A host process modifies files outside the application's protocol.

Do not assume bind mounts are portable across machines or environments.

## 4. Docker Named Volumes

Named volumes are managed by Docker and attached to containers by name:

~~~text
Docker volume: file-store-data
           |
           v
Container /var/lib/file-store
~~~

Compose example:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    volumes:
      - file-store-data:/var/lib/file-store

volumes:
  file-store-data:
~~~

When a container is recreated, the volume can be reattached by name. However, a volume is not a backup: operators can still delete volumes, prune unreferenced resources, or lose the host/storage backend.

Notably, **`docker compose down -v`** can delete named volumes declared in the Compose project. `prune` commands can also delete unreferenced volumes. Deployment and cleanup workflows must distinguish container lifecycles from data lifecycles.

If a volume is managed outside the Compose lifecycle, declare it as an external volume:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    volumes:
      - file-store-data:/var/lib/file-store

volumes:
  file-store-data:
    external: true
~~~

`external` only tells Compose not to create or delete that volume as a project resource; it does not protect the volume from direct operator deletion or backend failure.

## 5. tmpfs and Ephemeral Data

`tmpfs` stores data in host/kernel memory and is not persistent storage. It is suitable for:

- Sensitive temporary files that should avoid hitting disk.
- Rebuildable buffers or workspaces.
- Short-lived cache data.

Never place journals, checkpoints, commit manifests, or sole backups on `tmpfs`.

Docker Compose example:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    tmpfs:
      - /run/file-service-tmp:size=64m
~~~

Kubernetes also provides memory-backed `emptyDir`:

~~~yaml
volumes:
  - name: transient
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

A path name looking like `/var/lib` or `/data` does not make `tmpfs` persistent storage. Inspect the actual volume declaration.

## 6. Docker: Attaching a Bind Mount to a Host Path

Compose example using a bind mount:

~~~yaml
services:
  file-service:
    image: example/file-service:1.0
    user: "10001:10001"
    read_only: true
    volumes:
      - type: bind
        source: ./runtime-data
        target: /var/lib/file-store
        bind:
          create_host_path: false
~~~

Here:

- The container's root filesystem is set to read-only.
- The application runs with a designated UID/GID.
- Only the data directory is mounted writable.
- `create_host_path: false` requires the host path to exist beforehand, preventing accidental directory creation on misconfiguration.

Host path permissions must allow the process's UID/GID or ACL to write. Do not resolve failures by setting overly broad permissions. Check that your Compose version and runtime support the mount syntax used.

## 7. Docker: Inspecting Where Volumes Are Mounted

To determine where data actually resides, inspect container and volume metadata:

~~~powershell
docker inspect file-service
docker volume inspect file-store-data
~~~

In container details, check `Mounts`:

- `Type`: `bind` or `volume`.
- `Source`: host path or volume backing location reported by the runtime.
- `Destination`: path inside the container.
- `RW`: whether the mount is writable.

Do not hardcode Docker's internal volume backing paths into the application. Internal Docker-managed paths can change across OSes, drivers, or root directory configurations.

## 8. Kubernetes: emptyDir vs. PVC

`emptyDir` is created when a Pod is assigned to a node. It survives container restarts within the same Pod, but is deleted when the Pod is deleted:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: file-service
spec:
  containers:
    - name: app
      image: example/file-service:1.0
      volumeMounts:
        - name: workspace
          mountPath: /var/lib/file-store
  volumes:
    - name: workspace
      emptyDir: {}
~~~

This is an example of temporary workspace storage. If the Pod is replaced or rescheduled, data in `emptyDir` is not an independent persistence source.

## 9. Kubernetes PersistentVolumeClaim

A PVC requests storage from a `StorageClass` or an available `PersistentVolume`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: file-store-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: durable-block
~~~

The Pod mounts the claim into the container:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: file-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app: file-service
  template:
    metadata:
      labels:
        app: file-service
    spec:
      containers:
        - name: app
          image: example/file-service:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/file-store
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: file-store-data
~~~

PVCs decouple a workload's storage request from how storage is provisioned. Data can survive Pod deletion, though actual durability depends on the PV, CSI driver, backend, zone/node failure policy, and reclaim policy.

When a PVC is released, the PV's reclaim policy determines what happens to the backing storage:

| Policy | General behavior |
|---|---|
| `Retain` | Keeps PV and data for manual operator handling/reclamation |
| `Delete` | Requests the provisioner to delete the PV and corresponding backing storage if supported by the driver |

Do not treat `Retain` as a backup or `Delete` as safe cleanup. Before deleting a PVC, verify the reclaim policy, snapshots/backups, and recovery procedures of the storage class.

## 10. Access Modes Are Not Distributed Locks

Common access modes:

| Mode | General meaning |
|---|---|
| `ReadWriteOnce` (`RWO`) | Can be mounted read-write by a single node at a time per driver semantics |
| `ReadOnlyMany` (`ROX`) | Can be mounted read-only by multiple nodes if supported by the driver |
| `ReadWriteMany` (`RWX`) | Can be mounted read-write by multiple nodes if supported by the driver |
| `ReadWriteOncePod` (`RWOP`) | Restricts read-write mount to a single Pod on supporting drivers/clusters |

`RWO` does not mean only one Pod: multiple Pods on the same node can share the volume depending on semantics. Nor does `RWX` automatically make file operations safe when multiple writers update manifests, journals, or `CURRENT` simultaneously.

If multiple processes write to the same store, you still need locking protocols, leases, fencing, and commit coordination. Access modes are mount conditions at the Kubernetes/storage layer, not replacements for application concurrency control.

## 11. StatefulSet and Volume Claim Templates

For workloads with stable per-replica identity, a `StatefulSet` can provision a separate PVC per ordinal:

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: file-store
spec:
  serviceName: file-store
  replicas: 2
  selector:
    matchLabels:
      app: file-store
  template:
    metadata:
      labels:
        app: file-store
    spec:
      containers:
        - name: app
          image: example/file-service:1.0
          volumeMounts:
            - name: data
              mountPath: /var/lib/file-store
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: durable-block
        resources:
          requests:
            storage: 20Gi
~~~

Each Pod ordinal receives its own claim from the template. This is useful when each replica owns an independent store. It does not automatically replicate data across stores; the application still needs replication/backups if identical data or resilience against volume loss is required.

This example focuses on `volumeClaimTemplates`; in a complete manifest, `serviceName` must point to an appropriate Service (typically a headless Service). Deleting a StatefulSet or PVC can affect claim lifecycles depending on `persistentVolumeClaimRetentionPolicy`, reclaim policy, and cluster version behavior. Verify the actual policies before rollout or cleanup.

## 12. hostPath and Rescheduling Risks

Kubernetes `hostPath` mounts a node's local path into a Pod. It may suit node-pinned agents or workloads, but it does not move data to other nodes.

If the Pod is rescheduled:

- The new node may lack the path.
- The path may exist but contain different data.
- The Pod may start with an empty directory.
- Two nodes may hold two divergent copies of the store.

Use `hostPath` only when node affinity, backups, failover, and ownership are explicitly designed. For data that must move with the workload, use an appropriate PV/CSI backend.

## 13. Ephemeral Storage Limits Are Not Persistent Volume Quotas

Kubernetes can manage ephemeral storage for writable layers, container logs, and disk-backed `emptyDir`. Resource requests/limits for `ephemeral-storage` help the scheduler and kubelet manage temporary space; they do not turn the writable layer into persistent data.

Example:

~~~yaml
resources:
  requests:
    ephemeral-storage: "1Gi"
  limits:
    ephemeral-storage: "2Gi"
~~~

PVC capacity is a separate requirement. Track both if the application uses both a persistent volume for the store and ephemeral storage for temporary files, logs, or staging.

## 14. Identifying Where Data Lives by Tracing the Mount Path

For every path the application opens, trace:

~~~text
Application config
       |
       v
Container path: /var/lib/file-store
       |
       v
Container volumeMount / Docker mount
       |
       v
PVC / Docker volume / host path
       |
       v
CSI driver / Docker volume driver / host filesystem
       |
       v
Block device / network storage / cloud storage backend
~~~

At each layer, know:

- Resource ID or volume name.
- Storage class/driver.
- Host/node or zone affinity if applicable.
- Capacity and quota.
- Access mode.
- Encryption policy.
- Snapshot/backup policy.
- Reclaim/delete policy.
- Who has permissions to detach, delete, or prune.

If the final backend is unknown, there is insufficient basis to claim data survives a given failure mode.

## 15. Mount Targets Can Shadow Image Contents

When mounting a volume at `/var/lib/file-store`, any preexisting content at that path inside the image/container is hidden inside the container's namespace. This is normal mount behavior.

Risks:

- Image contains seed data, but an empty mount hides it.
- An init script writes data before mounting or to a different path.
- The application accidentally writes to `/var/lib/file-store/default` while the volume is mounted at `/data`.
- A deployment version changes the mount target and accidentally creates a new store.

Data seeding must be a separate bootstrap step that checks store identity and volume state. Never blindly copy default data into an empty volume without knowing whether it is a newly provisioned volume or an old volume misattached.

## 16. Verifying the Mount Before Opening the Store

The application should check:

1. Configured data root is the expected path.
2. The path exists and is a valid directory.
3. The store manifest exists.
4. Store ID in the manifest matches the expected environment ID.
5. Format version is supported.
6. The volume has read/write permissions matching the deployment mode.
7. `CURRENT` and the active generation are verified.

Never auto-create `STORE_ID`, `CURRENT`, or an empty manifest when opening an existing store if metadata is missing. Missing markers can indicate a missing mount or wrong volume attached.

Java NIO has no portable API to prove a path is a specific mount point. `Files.getFileStore`, `toRealPath`, and `Files.isDirectory` are useful observations, but they do not replace inspecting Docker/Kubernetes/host mount metadata.

## 17. Java: Verifying Store Identity

A durable manifest can store the store ID. The application obtains the expected ID from deployment configuration or an independent secret/configuration management source:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StoreIdentity {

    static void verify(
            Path configuredRoot,
            String expectedStoreId) throws IOException {

        Path root = configuredRoot.toAbsolutePath().normalize();
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Data root is not a directory");
        }

        Path manifest = root.resolve("STORE_ID");
        if (!Files.isRegularFile(
                manifest, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Missing STORE_ID; refusing to auto-initialize store");
        }

        String actual = Files.readString(
                manifest, StandardCharsets.UTF_8).trim();
        if (!actual.equals(expectedStoreId)) {
            throw new IOException(
                    "Store identity does not match environment");
        }
    }
}
~~~

This example illustrates a simple marker. In real systems, the store ID should live in a checksummed/signed manifest verified alongside `CURRENT`. The expected ID must come from a source independent of the volume; reading both expected and actual IDs from the same volume cannot detect a misattached volume. Do not auto-create the marker when opening an existing store.

## 18. FileStore Aids Observation, Not Proof of Mount Identity

Java can inspect `FileStore` metadata:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportStore(Path existingPath) throws IOException {
    FileStore store = Files.getFileStore(existingPath);
    System.out.println("name=" + store.name());
    System.out.println("type=" + store.type());
    System.out.println("total=" + store.getTotalSpace());
    System.out.println("usable=" + store.getUsableSpace());
}
~~~

This information helps identify which filesystem a path resides on and monitor capacity. However, multiple volumes can share the same name/type; network filesystems may return generic metadata; quotas might not be fully reflected. Use the volume ID from the orchestrator/driver and the store ID in the manifest as corroborating evidence.

## 19. Prevent the Application from Writing to the Container Layer When a Volume Is Missing

A dangerous failure mode occurs when a mount is missing while the directory still exists in the image:

~~~text
Expected:
  /var/lib/file-store -> persistent volume

Actual:
  /var/lib/file-store -> container writable layer
~~~

The application can still create files and appear to run normally. When the container is recreated, the data vanishes.

Mitigations:

- Require explicit volume declarations in deployment manifests.
- Verify the PVC is Bound and mounted before opening the application.
- Use a pre-provisioned store ID.
- Never bootstrap a new store when mode is `OPEN_EXISTING`.
- Include init/preflight checks and readiness gates.
- Log volume identity and generation in startup logs.

Checking `Files.isDirectory` alone is insufficient because the directory can exist inside the writable layer.

## 20. Permissions and UID/GID in Containers

A container may run with a UID different from the host path or volume owner. Align:

- Process UID/GID.
- Directory and file owner/group.
- POSIX modes or ACLs.
- Kubernetes `securityContext`.
- Whether the CSI driver supports ownership adjustments.
- Whether the root filesystem is read-only.

Kubernetes example:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      image: example/file-service:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: data
          mountPath: /var/lib/file-store
~~~

`fsGroup` and how ownership is applied depend on the volume type and CSI driver; not all drivers adjust ownership identically. Verify actual behavior before relying on it.

## 21. Read-Only Root Filesystem and Writable Data Mounts

A secure deployment typically sets the container root filesystem to read-only and opens writable mounts only for areas needing writes:

~~~text
/
  /app                  read-only image
  /etc/config           configuration mount
  /var/lib/file-store   persistent writable volume
  /run                  temporary runtime storage
  /tmp                  bounded temporary storage
~~~

Separate clearly:

- Durable state: snapshots, journals, manifests, indexes that must persist.
- Temporary state: staging, scratch, rebuildable caches.
- Configuration: mounted separately, never mixed into data.
- Logs: stdout/stderr or platform logging volume.

Never place journals in `/tmp` if `/tmp` is `tmpfs` or part of the writable layer.

## 22. Multiple Environments Must Have Distinct Storage Identities

Development, test, staging, and production must never accidentally share a volume:

| Environment | Storage | Policy |
|---|---|---|
| Development | Local named volume or bind mount | Easy reset, test data |
| Test/CI | Ephemeral volume created per run | Isolated, cleaned up after tests |
| Staging | Dedicated PVC/volume | Production-like for migration/restore rehearsals |
| Production | Provisioned storage with backups/monitoring | Retention, access control, recovery runbook |

Each environment should have its own store ID, namespace, encryption keys, and backup catalog. Do not rely solely on a folder name like `data-prod`; verify identity in the manifest and external configuration.

## 23. Never Attach the Same Store to Two Environments

Mounting a production volume into staging for a "quick check" can cause staging to:

- Run incompatible migrations.
- Write test data into production.
- Perform cleanup/compaction.
- Create a new `CURRENT` and cause production to read different state.
- Expose production data via broader access permissions.

If testing with production-like data is required, use an approved backup/snapshot, create an isolated clone, control secrets, and sanitize sensitive data per policy. Never let two environments open the same store writable unless the architecture explicitly supports multi-writer.

## 24. Rolling Deployments and Volume Attachment

When rolling out a new version:

- Determine whether old and new Pods can mount the volume concurrently.
- Verify access mode and driver attachment semantics.
- Use a migration lock or dedicated migration job.
- Ensure format compatibility between running and new binaries.
- Never allow two writers to publish `CURRENT` concurrently.
- Drain the old writer before transferring ownership if the volume supports only one writer.
- Retain backups and rollback generations throughout rollout.

With `ReadWriteOnce`, Kubernetes usually limits read-write mounting to a single node, not necessarily a single Pod. Two Pods on the same node can still see the same volume if the driver permits; the application still needs a lock/ownership protocol.

## 25. Stateful Data and Stateless Replicas

If multiple replicas serve requests while state is owned by a single storage node/service:

~~~text
             API replicas
          /       |       \
         v        v        v
       API-1    API-2    API-3
          \       |       /
           storage service
                  |
                  v
            persistent volume
~~~

This is typically easier to manage than having every API replica write directly to a file store. If a shared filesystem is required, you must verify locking, atomic rename, cache coherence, `fsync`, and failure semantics of that filesystem.

A shared volume does not automatically turn a file store into a distributed database. File operations and locks must have semantics guaranteed by the driver/filesystem.

## 26. Durability Across Storage Layers

A single `FileChannel.force(true)` call passes through multiple layers:

~~~text
Java FileChannel
      |
      v
Container runtime
      |
      v
Overlay / volume mount
      |
      v
Filesystem or network client
      |
      v
CSI / volume driver
      |
      v
Host kernel and block layer
      |
      v
Storage device or remote service
~~~

Final durability semantics depend on the entire stack. `force` asks Java/the provider to push changes per supported semantics, but it cannot make an unguaranteed backend durable. Read storage class/driver documentation and test crashes/restarts on the actual volume type.

Specifically, never infer that a network filesystem has local ext4/NTFS atomic rename, advisory lock, or `fsync` semantics. Test against the real production provider and topology.

## 27. Backups Are Not Copies of Container Images

A container image holds binaries and static assets; it does not inherently contain runtime data mounted from volumes. Backups must include:

- Store manifest and `CURRENT`.
- Required snapshots and journals/segments.
- Indexes if non-rebuildable or required by policy.
- Deduplication/transaction metadata.
- Encryption metadata and key retrieval procedures.
- Backup manifest, checksums, and source generation.

Never back up only the writable layer and assume you have the entire store. Nor should you copy an actively written volume without a snapshot/coordination protocol.

## 28. Consistent Snapshots and Backups

To produce a consistent backup:

1. Pin the generation or capture a snapshot per the storage protocol.
2. Ensure writer commit boundaries are established.
3. Take a filesystem/volume snapshot or read immutable generations.
4. Copy artifacts according to the manifest.
5. Verify sizes and checksums.
6. Publish the `COMPLETE` backup manifest.
7. Release the source pin after backup completion.

Storage-level snapshots may be crash-consistent without necessarily being application-consistent. If the application needs journal flushes or write freezes for logical consistency, coordinate via an application quiesce/checkpoint protocol.

## 29. Restoring to Another Node or Environment

Restoring requires:

- Provisioning a new volume or isolated namespace.
- Verifying storage class/capacity.
- Attaching the volume at the proper mount path.
- Restoring backup data and verifying checksums.
- Verifying store ID and environment ID.
- Checking owner/UID/GID.
- Running recovery on the restored copy.
- Checking format compatibility.
- Opening readiness only after verification.

Never attach a volume already mounted writable elsewhere if the backend/access mode does not support it. Never let the new environment serve traffic before verifying it is using the intended restored copy.

## 30. Migrating Storage Between Hosts or StorageClasses

A storage migration can follow:

1. Create the destination volume.
2. Pin a snapshot or put the writer into maintenance/quiesce.
3. Copy data and metadata.
4. Verify checksums and manifest.
5. Run a recovery test on the destination volume.
6. Switch configuration/mounts to the new volume.
7. Start a single writer on the destination.
8. Verify readiness and smoke tests.
9. Retain the source volume throughout the rollback window.
10. Delete the source only when allowed by the rollback window and backup policy.

Do not copy a live changing directory with ordinary file copy commands and treat it as a consistent snapshot.

## 31. Inspecting Mounts and Storage Outside the Application

Docker:

~~~powershell
docker inspect file-service
docker volume inspect file-store-data
docker exec file-service sh -c "df -T /var/lib/file-store"
~~~

Kubernetes:

~~~powershell
kubectl get pod file-service -o yaml
kubectl describe pod file-service
kubectl get pvc
kubectl get pv
kubectl describe pvc file-store-data
~~~

On Linux hosts/containers when permitted:

~~~sh
findmnt /var/lib/file-store
df -hT /var/lib/file-store
df -i /var/lib/file-store
stat /var/lib/file-store
mount
~~~

These commands are inspection tools; outputs must be cross-checked against resource IDs, storage classes, and deployment mount configuration. `df` shows filesystems visible from the current namespace and does not replace orchestrator inventory.

## 32. Inspecting Paths and Mounts from Java

Java can verify path existence, resolve paths, and inspect `FileStore`:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class StorageInspector {

    record StorageObservation(
            Path realPath,
            String fileStoreName,
            String fileStoreType,
            long usableBytes) {
    }

    static StorageObservation inspect(Path configuredRoot)
            throws IOException {

        Path real = configuredRoot.toRealPath(
                LinkOption.NOFOLLOW_LINKS);
        if (!Files.isDirectory(real, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root is not a directory");
        }

        FileStore store = Files.getFileStore(real);
        return new StorageObservation(
                real,
                store.name(),
                store.type(),
                store.getUsableSpace());
    }
}
~~~

`toRealPath` and `FileStore` help detect unexpected path resolution and inspect the filesystem. They do not confirm whether a path is a specific PVC or named volume. Cross-check against volume IDs and store IDs from deployment.

## 33. Do Not Use Files.exists as Proof the Mount Is Ready

A directory can exist in the container image or writable layer even when a volume mount is missing. Furthermore, `Files.exists` can return `false` if the provider cannot determine existence due to permission/I/O errors.

Startup checks should:

- Verify the mount via the orchestrator/init process or provider metadata.
- Read the pre-provisioned manifest/store ID.
- Verify the expected ID from an independent configuration source.
- Check permissions and `FileStore`.
- Refuse to bootstrap a new store when mode is `OPEN_EXISTING`.

If no portable API exists to verify the mount, perform verification at the deployment layer and pass the result/volume identity to the application under a controlled contract.

## 34. Managing Volume Lifecycles

Data volume lifecycles must be independent of container lifecycles:

| Event | Writable layer | Named volume/PVC |
|---|---|---|
| Process restart | Retained if container object remains | Retained |
| Container recreate | Old layer does not carry over to new container | Can be remounted |
| Pod container restart | Container writable layer is recreated | Volume remains mounted |
| Pod deletion | Gone | PVC/PV may remain |
| Node loss | Depends on node disk | Depends on backend and attach/recovery policy |
| Volume prune/delete | Not applicable | May be lost without backups/snapshots |
| Storage backend loss | Not applicable | May be lost or unavailable |

Define retention/deletion policies for volumes, snapshots, and backups. Never let deployment pipelines automatically delete stateful resources under the same rules as stateless containers.

## 35. CI and Test Environments

Tests need separate volumes per run or per worker:

- Never let two test runs write to the same store.
- Generate fresh store IDs for fixtures.
- Clean up volumes after tests per cleanup policy.
- Test container recreation while retaining the volume.
- Test attaching the wrong volume and verify startup refuses.
- Test an empty volume in `OPEN_EXISTING` mode.
- Test read-only mounts.
- Test permission/UID mismatches.
- Test crashes/restarts on the actual volume driver.

CI can use local volumes for speed, but that does not prove production CSI/network storage semantics. Maintain a group of integration tests on a storage class equivalent to production.

## 36. Observability for Data Placement

Application and deployment should record:

| Field/metric | Purpose |
|---|---|
| `environmentId` | dev/test/staging/prod |
| `storeId` | Logical store identity |
| `volumeId`/PVC name | Attached storage resource |
| `mountPath` | Path inside container |
| `fileStoreName`/`type` | Observations from Java provider |
| `generation` | Active generation |
| `storageClass` | Provisioned storage type |
| `node`/`zone` | Workload/storage placement if applicable |
| `usableBytes` | Provider-reported capacity |
| `mountReadOnly` | Mount mode |
| `startupStoreIdentityFailures` | Wrong mount or wrong store |
| `storageMountUnavailable` | Volume unavailable |

Never log credentials, encryption keys, or business data. Avoid high-cardinality labels; detailed volume/store identities can go into structured logs.

## 37. Common Mistakes

- **Writing to the writable layer:** files exist while the container runs but vanish upon recreation. Use persistent mounts.
- **Assuming named volumes are backups:** volumes can still be deleted or backends lost. Create independent backups and rehearse restores.
- **Using `emptyDir` for journals:** data is lost when the Pod is deleted. Use an appropriate PVC/PV.
- **Using `tmpfs` for snapshots:** data lives only in memory. Use only for scratch.
- **Using `hostPath` without node affinity:** a Pod moving to another node sees a different/empty directory.
- **Assuming `RWO` guarantees a single writer:** `RWO` is usually per node, not a substitute for application locks.
- **Treating `RWX` like a distributed database:** shared filesystems do not automatically guarantee transactions/concurrency.
- **Auto-creating the store when the mount is missing:** the application can write into the writable layer or wrong mount point.
- **Ignoring UID/GID:** processes fail to write or require overly broad permissions.
- **Letting staging use production volumes:** migrations or cleanup can corrupt real data.
- **Backing up while a writer is mutating:** the copy may not belong to a consistent generation.
- **Testing only on local filesystems:** does not prove locking, renames, and forcing on production storage.
- **Deleting volumes alongside containers:** deployment pipelines can destroy stateful data.

## 38. Recommended Deployment Workflow

When deploying file persistence in Docker/Kubernetes:

1. Classify which files are durable, temporary, cache, config, and logs.
2. Choose bind mount, named volume, or PVC/PV based on topology and failure model.
3. Define backend, storage class, access mode, reclaim policy, and node/zone behavior.
4. Create the volume before running the application.
5. Attach the volume at the right mount path and set proper UID/GID/ACLs.
6. Configure a read-only root filesystem if possible.
7. Pass expected environment ID/store ID from an independent source.
8. Verify mount, store identity, `CURRENT`, and manifest at startup.
9. Bootstrap a new store only in an explicitly designated mode.
10. Maintain an ownership/locking protocol suited to the number of writers.
11. Back up/snapshot using an application-consistent protocol.
12. Test container recreation, Pod rescheduling, node failure, and restoration.
13. Preserve volumes across deployments/rollbacks; separate volume cleanup from container cleanup.
14. Monitor volume identity, capacity, mount state, and integrity.

## Conclusion

Where an application sees a file does not tell you whether the data is durable. Container writable layers belong to the container object; bind mounts depend on host paths; Docker named volumes have an independent lifecycle yet can still be deleted; `tmpfs` and Kubernetes `emptyDir` are ephemeral areas; PVCs/PVs are designed to exist independently of Pods yet still depend on drivers, backends, and reclaim policies. Trace mounts down to the storage backend, verify store IDs from independent sources, check permissions and access modes, and enforce concurrency protocols at the application layer. Backups must be independent of containers/volumes and verified before restoration. Only open readiness once the application confirms it is using the right volume and the right store.
