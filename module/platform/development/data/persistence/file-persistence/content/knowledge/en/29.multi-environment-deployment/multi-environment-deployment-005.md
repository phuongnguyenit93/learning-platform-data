# Distinguishing Container Ephemeral Writable Layers from External Mounted Storage

When running a Java application in a container, a writable path does not mean data will survive container replacement. A container has its own writable layer sitting atop the image. This layer is suitable for temporary files, caches, and data scoped to the container's lifecycle. Data that must survive deployments, rescheduling, or container recreation must reside on storage with an independent lifecycle, attached to the container at a configured mount point.

File persistence requires clearly distinguishing three things: **the path inside the application**, **the filesystem that path actually belongs to**, and **the lifecycle of the storage backend**. An application may write to the same pathname across two runs, writing to the writable layer on the first run and to a persistent volume on the second. If the mount is missing, the application can even write to a same-named directory beneath it in the image and report success until the container is removed.

This lesson explains how to distinguish a container's writable layer from volumes, bind mounts, and PersistentVolumes; how to configure the storage root in Java; how to verify mounts before serving requests; and how to deploy safely across Docker, Kubernetes, and dev/test/staging/production environments. The focus is on ensuring data files, journals, indexes, locks, and backups have the right lifecycle and durability contract.

The Java examples use APIs available since Java 11 and `record` since Java 16; use Java 17 or later, or replace `record` with a class if the project targets a lower source level.

## 1. Three Layers to Distinguish

An application running inside a container typically sees a unified directory tree. However, data can originate from several distinct layers:

| Layer | Source | Typical lifecycle | Suitable for |
|---|---|---|---|
| Image layers | Built image, usually read-only | Per image version | JARs, libraries, default configs, static files |
| Container writable layer | Container's writable layer above the image | Per container | Temp files, rebuildable caches, ephemeral logs |
| Mounted storage | Named volume, bind mount, PVC, or other backend | Per volume/backend lifecycle | Records, journals, snapshots, and data to keep |

A container reads from image layers and writes to the writable layer via copy-on-write. When a container is deleted, that container's writable layer is discarded. The image remains, but changes residing solely in the writable layer do not carry over to a new container.

A volume mounted into a container shadows image contents at the mount point. When the application reads or writes that path, operations go to the volume. If the mount is omitted, the application may see the underlying directory inside the image again and write to the writable layer. Thus, checking `Files.isWritable(path)` alone is insufficient to prove a path sits on persistent storage.

## 2. How Does the Container Writable Layer Work?

Suppose an image contains the directory:

~~~text
/opt/app/
  app.jar
  config/
  data/
~~~

The application writes to `/opt/app/data/store.bin`. If there is no mount at `/opt/app/data`, the file is created in the container's writable layer. Restarting the container while keeping the same container object may still see that file, but once the container is removed and recreated, the old layer is gone.

This causes a common misconception: "restarting the container still shows the data" does not prove data is durable. Distinguish:

- **Restarting the process inside the same container:** the writable layer persists.
- **Restarting the same container object:** the writable layer usually persists.
- **Removing and creating a new container:** the old writable layer is discarded.
- **Redeploying or rescheduling the workload:** the new container gets a fresh writable layer.
- **Node replacement:** data in the node/container writable layer is not guaranteed to remain.

An image is not a place to update runtime data. Building images or committing containers can produce new images, but that is not a strategy for persisting records, journals, or transaction state.

The writable layer also consumes ephemeral storage on the node. When an application writes unbounded caches or logs into this layer, the node can run out of space and the orchestrator can evict the Pod/container. Enforce limits on scratch space, clean up temp files, and monitor `ephemeral-storage`; do not treat writable layer space as a long-term data storage quota.

## 3. A Mount Point Does Not Automatically Imply Durability

The term "volume" does not by itself guarantee data lives forever. You must know the mount type and backend:

| Mount type | Can survive container replacement? | Limitations to understand |
|---|---|---|
| Docker named volume | Yes, unless the volume is deleted | Operators or cleanup commands can still delete the volume |
| Docker bind mount | Yes, while the host path exists | Tied to a specific host; backups and permissions are host-managed |
| Kubernetes PersistentVolumeClaim | Typically exists independently of Pod | Depends on PV, StorageClass, reclaim policy, and backend |
| Kubernetes `emptyDir` | Across container restarts in the same Pod | Deleted when the Pod is evicted or removed from the node |
| `tmpfs` | No | Data lives in memory, lost on unmount or node stop |
| Container writable layer | No across container replacement | Tied to container lifecycle |

Even persistent volumes span many backend types: local disk, network block storage, NFS/SMB, distributed filesystems, or cloud storage services. Each has different semantics for atomic rename, file locking, cache coherence, `force`/`fsync`, snapshots, and failure domains.

Define durability according to application requirements: must data survive process restarts, container replacement, Pod rescheduling, node loss, or an entire provider availability zone failure? Each level requires an appropriate backend and backup procedure.

## 4. Mounts Shadow Existing Directories Inside the Image

Suppose a Dockerfile creates `/var/lib/myapp/data` and copies a sample file into it. When a volume is mounted at that exact path, preexisting image content at the mount point is hidden by the volume's contents. The application does not see the sample file unless the volume is unmounted.

This can cause startup errors if the application expects a default file from the image. Keep separate:

- Default configuration files and schemas/migrations live in the image or are injected via config.
- Runtime data resides in mounted storage.
- Initial seed data must be copied/imported through a controlled bootstrap step.

Do not use a startup script to overwrite data from the image into the volume on every container start. If data seeding is needed, make it an idempotent, versioned/marker-checked operation that runs only when a new volume is provisioned and has an explicit verification step.

## 5. Choosing the Storage Root Path in a Java Application

Do not hardcode an environment-specific storage root:

~~~java
Path root = Path.of("/var/lib/myapp/data");
~~~

The path should come from deployment configuration:

~~~java
import java.nio.file.Path;

final class StorageSettings {
    static Path requiredRoot() {
        String configured = System.getenv("APP_DATA_DIR");
        if (configured == null || configured.isBlank()) {
            throw new IllegalStateException("APP_DATA_DIR is required");
        }
        return Path.of(configured).toAbsolutePath().normalize();
    }
}
~~~

In Docker, the value might be `/var/lib/myapp/data`. In Kubernetes, a container might mount a PVC at the same path. On a developer machine, configuration might point to a dedicated workspace directory or a temporary test directory. The domain layer does not need to know this difference.

Do not silently fall back to `./data`, `/tmp/data`, or a default folder if the environment variable is missing. Such a fallback can let the application run normally while writing to the writable layer or an unbacked-up disk.

## 6. Verifying the Storage Root at Startup

A dangerous bug occurs when a volume mount is missing while the mount point directory still exists inside the image. Java creates files there successfully, yet the files live in the writable layer. When the container is replaced, the data disappears.

A practical safeguard is provisioning the volume with a known storage identity marker. The marker lets the application confirm it is opening the intended data area:

~~~text
/var/lib/myapp/data/
  .storage-identity
  records/
  journal/
  index/
  staging/
~~~

The `.storage-identity` file holds an ID assigned during provisioning, such as `orders-prod-region-a-v1`. The application receives the expected ID through separate configuration and compares them at startup. A marker is not a security mechanism against an attacker with write access to the volume; it is a guard against missing mounts, empty mounts, or wrong-environment mounts.

Verification example:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

final class StorageRootValidator {
    static Path validate(Path configuredRoot, String expectedIdentity)
            throws IOException {
        Path root = configuredRoot.toAbsolutePath().normalize();
        BasicFileAttributes attributes = Files.readAttributes(
            root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

        if (!attributes.isDirectory() || attributes.isSymbolicLink()) {
            throw new IOException("Storage root is not a real directory");
        }

        Path marker = root.resolve(".storage-identity");
        BasicFileAttributes markerAttributes = Files.readAttributes(
            marker, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!markerAttributes.isRegularFile() || markerAttributes.isSymbolicLink()) {
            throw new IOException("Storage identity marker is invalid");
        }

        String actual = Files.readString(marker, StandardCharsets.UTF_8).strip();
        if (!expectedIdentity.equals(actual)) {
            throw new IOException("Mounted storage identity does not match configuration");
        }
        return root.toRealPath();
    }
}
~~~

This example requires the root and marker to be pre-provisioned. It intentionally avoids calling `createDirectories(root)`, because if the mount is absent, that call could create the directory inside the writable layer. In production, control permissions on the marker and root, and apply symlink/TOCTOU protections suitable for the threat model.

The marker verifies logical identity; it does not prove the backend resists power loss or meets RPO. Those properties must be verified at the infrastructure layer.

## 7. Creating Subdirectories After Verifying the Mount

After validating the root, the adapter can create application-owned subdirectories:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StorageLayout(
        Path root,
        Path records,
        Path journal,
        Path index,
        Path staging,
        Path locks) {

    static StorageLayout initialize(Path validatedRoot) throws IOException {
        Path records = Files.createDirectories(validatedRoot.resolve("records"));
        Path journal = Files.createDirectories(validatedRoot.resolve("journal"));
        Path index = Files.createDirectories(validatedRoot.resolve("index"));
        Path staging = Files.createDirectories(validatedRoot.resolve("staging"));
        Path locks = Files.createDirectories(validatedRoot.resolve("locks"));
        return new StorageLayout(
            validatedRoot, records, journal, index, staging, locks);
    }
}
~~~

In a real deployment, verify each subdirectory is not a symlink and remains inside the root. Only the adapter owns directory creation. Use cases must never create directories on a per-request basis.

Do not place staging in `/tmp` if publication relies on atomic rename into the volume. Temp files must reside on the same filesystem as the target; the simplest way is creating them directly in the target's parent directory. A temp file in the writable layer and a target in a mounted volume can reside on different filesystems, causing atomic move to fail with a cross-device error.

## 8. Atomic Replacement Must Occur on the Same Filesystem

A safe-replace write typically creates a temp file, writes completely, forces it, and renames to publish. In containers, temp placement is critical:

~~~java
Path target = layout.records().resolve(recordName);
Path temp = Files.createTempFile(
    target.getParent(), ".pending-", ".tmp");
~~~

The temp file is created in the same parent as the target, keeping it on the same filesystem unless the directory is unexpectedly swapped. Avoid this pattern:

~~~java
Path temp = Path.of("/tmp", "record.tmp");
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
~~~

`/tmp` may be `tmpfs` or reside on the writable layer, while the target is on a persistent volume. Then the two paths belong to different `FileStore` instances; `ATOMIC_MOVE` may throw `AtomicMoveNotSupportedException` or a cross-device error. Never fall back to copy-then-delete and still claim the operation is atomic.

Even when temp and target share a volume, atomic move and target replacement semantics depend on the provider/filesystem. `FileChannel.force(true)` also does not by itself prove directory entries are durable across platforms. Verify behavior on the actual volume type and document the durability contract.

## 9. Docker Named Volumes

A Docker named volume has a lifecycle independent of the container. A Compose example:

~~~yaml
services:
  app:
    image: example/file-store-app:1.0
    environment:
      APP_DATA_DIR: /var/lib/myapp/data
      APP_STORAGE_ID: orders-dev-v1
    volumes:
      - app-data:/var/lib/myapp/data
    read_only: true
    tmpfs:
      - /tmp

volumes:
  app-data:
~~~

The container's root filesystem is set to read-only. The volume remains writable at the mount point; `/tmp` is a `tmpfs` for disposable temporary files. The application must create atomic-replace temp files inside the volume, not in `/tmp`.

Named volumes persist after container deletion unless an explicit volume deletion occurs. Cleanup commands can delete volumes; for instance, `docker compose down -v` removes Compose-managed volumes. Deployment and cleanup procedures must separate container deletion from data deletion.

With local Docker, named volumes usually reside on the host managed by Docker. If the host is lost, local volumes may also be lost. For production, establish backups and replication on an appropriate backend.

## 10. Docker Bind Mounts

A bind mount maps a specific host directory into the container:

~~~yaml
services:
  app:
    image: example/file-store-app:1.0
    environment:
      APP_DATA_DIR: /var/lib/myapp/data
    volumes:
      - type: bind
        source: ./runtime-data
        target: /var/lib/myapp/data
~~~

Bind mounts are convenient in development because files are directly observable on the host. However, the source path depends on the machine running Docker. In production, the source must be a pre-provisioned directory with proper ownership, permissions, backups, and capacity.

Important caveats:

- Relative source paths are interpreted relative to Docker Compose's working directory.
- On Docker Desktop, host paths pass through a filesystem sharing layer; performance and locking semantics can differ from native Linux.
- The container UID/GID must have write permission on the source.
- Never mount an entire home directory or directory holding unrelated data into the application.
- Avoid having two uncoordinated applications mutate the same data tree.

Bind mounts do not create backups automatically. Backups must be executed by host policies, snapshot agents, or storage tools.

## 11. Kubernetes PersistentVolume and PersistentVolumeClaim

In Kubernetes, a Pod references a PVC; the PVC requests capacity and an access mode. A simple example:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: standard
~~~

The Deployment mounts the claim at the data path:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: file-store-app
spec:
  replicas: 1
  selector:
    matchLabels:
      app: file-store-app
  template:
    metadata:
      labels:
        app: file-store-app
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: example/file-store-app:1.0
          env:
            - name: APP_DATA_DIR
              value: /var/lib/myapp/data
            - name: APP_STORAGE_ID
              value: orders-prod-v1
          volumeMounts:
            - name: app-data
              mountPath: /var/lib/myapp/data
      volumes:
        - name: app-data
          persistentVolumeClaim:
            claimName: app-data
~~~

This manifest illustrates the structure. UID/GID, `fsGroup`, `StorageClass`, capacity, and access mode must match the CSI driver and cluster policy. Some drivers do not support `fsGroup` or manage permissions differently.

PVCs decouple storage lifecycles from Pods. When a Pod is recreated, Kubernetes can mount the same claim into the new Pod if backend and topology allow. Still, retaining a PVC does not mean data is backed up; volumes can still be deleted or backends can fail.

When designing lifecycles, check both the PersistentVolume's reclaim policy and StatefulSet claim retention policies. With a `Delete` reclaim policy, deleting a PVC can cause the provisioner to delete the PV and underlying storage asset. With `Retain`, the PV and data are usually preserved for manual operator reclamation. StatefulSets can also be configured to retain or delete PVCs on scale-down or StatefulSet deletion; never infer behavior solely from Pod replacement. Test deletion workflows in staging and confirm volumes survive before running cleanup commands in production.

## 12. Do Not Confuse `emptyDir` with Persistent Volumes

`emptyDir` creates a shared directory for containers within the same Pod:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
containers:
  - name: app
    volumeMounts:
      - name: scratch
        mountPath: /var/tmp/app
~~~

`emptyDir` survives container restarts inside a Pod, but is deleted when the Pod is removed from the node. Using `emptyDir` for journals or primary records risks losing data on rescheduling.

`emptyDir.medium: Memory` uses `tmpfs` and counts against node/container memory accounting in Kubernetes. It is a scratch space, not persistent disk.

Use `emptyDir` for rebuildable caches, intermediate job files, scratch space, or data exchanged between a sidecar and app in the same Pod when the Pod lifecycle suffices. Never use it as the sole store for data that must outlive Pod replacement.

## 13. Access Modes Do Not Replace Concurrency Control

Kubernetes PVCs have access modes such as `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod` depending on driver/version. Understand them accurately:

- `ReadWriteOnce` generally limits read-write mounting to one node, not necessarily one Pod.
- `ReadWriteMany` allows multiple nodes to mount read-write if supported by the backend.
- `ReadWriteOncePod` limits read-write usage to a single Pod when supported by the CSI driver.
- Access modes describe mount capability; they do not lock individual records or transactions.

If multiple replicas write to a single volume, the application still needs a writer coordination protocol. `FileLock` may be unreliable on some network filesystems or CSI backends. Test lock semantics and cache coherence on the exact driver. If the storage engine supports only a single writer, run one active replica or use leader election with fencing tokens.

Never scale a Deployment to multiple replicas solely because the PVC permits RWX. Explicitly design for single-writer, coordinated multi-writer with locking, or independent append-only partitions.

## 14. StatefulSets and Per-Replica Volumes

If each replica has its own data, a `StatefulSet` with `volumeClaimTemplates` is usually preferable to a shared claim:

The example below assumes a headless Service named `file-worker` exists for the StatefulSet. The manifest focuses on per-ordinal claims.

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: file-worker
spec:
  serviceName: file-worker
  replicas: 3
  selector:
    matchLabels:
      app: file-worker
  template:
    metadata:
      labels:
        app: file-worker
    spec:
      containers:
        - name: worker
          image: example/file-worker:1.0
          env:
            - name: APP_DATA_DIR
              value: /var/lib/myapp/data
          volumeMounts:
            - name: data
              mountPath: /var/lib/myapp/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: standard
        resources:
          requests:
            storage: 20Gi
~~~

Each ordinal gets its own claim, such as `data-file-worker-0`. This fits when data is partitioned by replica with clear routing/ownership. It does not automatically replicate between replicas. If Pod 0 fails, claim 0's data remains tied to that ordinal per storage backend semantics; another worker cannot read that data unless the design permits reattachment/migration.

If data must be shared or fail over across replicas, use a shared backend or an explicitly designed replication protocol rather than expecting per-replica volumes to sync themselves.

## 15. Permissions, UID/GID, and Rootless Containers

A volume can mount cleanly while the application fails to write due to mismatched owner/mode. Never work around this by running containers as root or setting `chmod 777`.

Verify the UID/GID the JVM runs under, owner and mode of root/marker/subdirectories/files, `fsGroup` or CSI permission mechanisms, rootless Docker user namespace mappings, SELinux/AppArmor if active, and read-only mounts plus read-only root filesystems.

Java can verify effective permissions using a probe file after validating identity:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StorageWriteProbe {
    static void verifyWritable(Path root) throws IOException {
        Path probe = Files.createTempFile(root, ".write-probe-", ".tmp");
        try {
            Files.writeString(probe, "probe");
        } finally {
            Files.deleteIfExists(probe);
        }
    }
}
~~~

The probe proves the current process can create, write, and delete a file at check time. It does not prove sufficient capacity for future data, atomic move support, or durable forcing.

## 16. Read-Only Root Filesystems and Separate Writable Mounts

Containers should run with a read-only root filesystem whenever possible. Mount only the paths that require writes:

~~~text
/
├── app/                  read-only image
├── etc/app/              read-only config
├── var/lib/myapp/data/   persistent volume
└── tmp/                  tmpfs or ephemeral scratch
~~~

This clarifies data boundaries and minimizes where the application can write. Temporary write directories like `/tmp` need quotas/size limits to avoid filling the node. File persistence must never use scratch directories to store commit state.

If the application writes logs to files, decide whether logs belong to ephemeral streams collected by the runtime or to a persistent volume. In containers, stdout/stderr with a log collector is usually preferred over retaining unbounded logs in the writable layer.

## 17. Separating Dev, Test, Staging, and Production Environments

Never share production volumes with development or testing. Each environment requires its own storage root, identity, permissions, and backup policy:

| Environment | Appropriate storage | Data | Rules |
|---|---|---|---|
| Developer local | Separate bind mount or named volume | Fixtures/sandbox | Easy reset, contains no real data |
| Unit/integration tests | `@TempDir` or temp volume | Test-generated data | Each test scenario gets its own root |
| CI | Runner ephemeral volume | Seeded fixtures | Deleted after job, never used as backup |
| Staging | Separate PVC/bind mount | Anonymized data copy | Tests migrations, restores, and rollouts |
| Production | Managed storage backend | Real data | ACLs, encryption, snapshots, backups, and restore drills |

Separate by namespace or project, storage account, bucket/volume, encryption key, and IAM identity. Do not merely create a folder named `prod` inside a shared volume and treat it as a security boundary.

Staging should use authorized, anonymized data when needed. Production backups should never be mounted directly onto developer workstations.

## 18. Per-Environment Configuration with a Unified Application Contract

The application should read a consistent configuration set:

~~~text
APP_DATA_DIR
APP_STORAGE_ID
APP_STORAGE_MODE
APP_LOCK_TIMEOUT
APP_MAX_RECORD_BYTES
~~~

Values differ by environment, while meanings remain constant. Example:

~~~text
Development:
  APP_DATA_DIR=/workspace/runtime/dev-data
  APP_STORAGE_ID=orders-dev-v1

Staging:
  APP_DATA_DIR=/var/lib/myapp/data
  APP_STORAGE_ID=orders-staging-v1

Production:
  APP_DATA_DIR=/var/lib/myapp/data
  APP_STORAGE_ID=orders-prod-region-a-v1
~~~

Never bake backend secrets or credentials into images. Use secret managers or the platform's secret injection mechanism. If the storage backend requires encryption keys, manage key lifecycles independently of the volume and ensure restores can access the corresponding keys.

The application should not guess its environment from hostname or path. Inject explicit configuration and validate it at startup.

## 19. Protecting Against Wrong Mounts or Missing Mounts

Recommended guards:

1. `APP_DATA_DIR` is mandatory, with no fallback.
2. Root must exist and be a directory per provisioning policy.
3. Storage identity marker must match the environment.
4. Marker and root must not be symlinks if policy requires.
5. The application runs under a UID/GID without write permission to other directories.
6. Readiness succeeds only after root validation and recovery finish.
7. Alert when mounts vanish, filesystems go read-only, or I/O errors spike.

If the backend detaches while the app is running, I/O operations may hang or error depending on the filesystem. Never auto-create a new root at the old path and keep writing. Transition the instance to unavailable/read-only and let the orchestrator/operator follow the runbook.

Markers cannot prevent every mount error. Combine them with mount source/backend checks via host/orchestrator operational tools. Java NIO has no portable API to assert that a path is a specific PVC or mount point.

## 20. Storage Identity and Preventing Cross-Environment Mounts

A volume should carry an identity unambiguous across environments:

~~~text
.storage-identity
  orders-prod-region-a-v1

.storage-manifest
  formatVersion: 3
  storeId: 7e1b...
  createdAt: 2026-04-12T08:00:00Z
~~~

The identity marker answers "is this the volume this configuration expects?". The manifest answers "which schema/generation does this store belong to?". Do not merge both purposes into one unversioned value.

When restoring a backup into staging, decide whether to keep the original store ID or assign a new one. Prevent staging and production from simultaneously writing under the same store identity or onto the same volume. Volume cloning should be recorded as an intentional lifecycle action.

## 21. Rollouts, Rollbacks, and Data Migration

Replacing an image does not roll back data on a persistent volume. If the new version changes formats, rolling back the old image may fail to read migrated records.

Use an expand-migrate-contract strategy:

1. **Expand:** release readers supporting both old and new formats, with backward-compatible schema additions.
2. **Migrate:** convert data in checkpointed, backed-up, idempotent batches.
3. **Verify:** validate checksums, counts, revisions, and business invariants.
4. **Switch:** switch writers to the new format.
5. **Contract:** remove old format support only after the rollback window closes.

If migration requires downtime, readiness must wait until migration completes. If migration runs online, use a lock/lease or protocol version to prevent two replicas from migrating concurrently.

Never use Docker image layers to store migration output. Images are immutable artifacts; migrated data must live on the storage root.

## 22. Backups and Snapshots Must Live Outside the Container Lifecycle

Backups must be managed by the storage platform or a separate workflow:

- Snapshot volumes under a supported consistency model.
- Quiesce the application or use journal barriers if snapshots are only crash-consistent.
- Store backups in a separate failure domain.
- Retain manifest, format version, checksums, and store identity.
- Encrypt backups and control access permissions.
- Periodically test restoring into an isolated volume.
- Measure actual RPO/RTO via restore drills.

Block volume snapshots may guarantee only crash-consistency, not application-consistency across multiple files. If records, journals, and indexes are updated separately, require a snapshot barrier or recovery protocol on restore.

Do not treat `docker export`, `docker commit`, or image rebuilds as runtime data backups. They do not replace snapshots/backups of mounted storage.

## 23. Production Observability and Diagnostics

Monitor both application and storage:

| Metric | Signal to watch |
|---|---|
| Storage root validation failures | Missing mount, wrong marker, or misconfiguration |
| Read/write error rate | Permissions, unavailable backend, or corruption |
| Free/usable bytes | Volume filling up or nearing quota limits |
| Write/force latency | Slow backend, throttling, or growing queues |
| Lock wait/timeout | Multiple writers or abnormal lock backend behavior |
| Atomic move failures | Temp/target on different filesystems or unsupported provider |
| Recovery duration | Journal backlog or unclean shutdown |
| Backup age and restore test results | Data loss exposure during incidents |

Logs should record storage identity, environment, operation ID, and error codes while avoiding record payloads or secrets. Absolute paths can reveal infrastructure details; log them only when allowed by policy.

Readiness should fail if the storage root is invalid or recovery is incomplete. Liveness should not fail simply on a transient I/O error if continuous restarts would worsen the situation. Use alerts and appropriate degraded/unavailable states.

## 24. Runbook When a Container Loses Data

When operators report data missing after a deploy:

1. Identify old and new containers/Pods and the replacement timestamp.
2. Inspect `APP_DATA_DIR` and mount configuration on both.
3. Check the storage identity marker and volume/PVC identity.
4. Determine whether files were written to the writable layer, `emptyDir`, `tmpfs`, or a persistent backend.
5. Check whether the PVC/volume still exists, its attachment status, and reclaim policy.
6. Check the most recent backend snapshot/backup.
7. Preserve existing volumes and evidence; do not hastily delete or recreate claims.
8. Restore into a separate staging volume, verify, and only then cut traffic over.
9. Document the root cause and add missing startup guards/alerts.

Never create an empty directory at the same pathname and restart the app before locating the old volume. That can obscure original data or cause the app to keep writing to the wrong place.

## 25. Testing Matrix by Storage Type

| Scenario | Writable layer | Named volume/bind mount | Target PVC/backend |
|---|---|---|---|
| Write then restart process | Data may persist | Persists | Persists |
| Remove/create container | Lost | Persists if volume kept | Independent of Pod |
| Remove mount while keeping mountpoint | May write accidentally to layer | Not applicable | May write accidentally if root falls back |
| Start with missing/wrong marker | Startup must fail | Startup must fail | Startup must fail |
| Atomic move within same root | Per filesystem layer | Per backend mount | Per CSI/backend |
| Atomic move from `/tmp` to data | May cross filesystems | May cross filesystems | May cross filesystems |
| Two processes writing concurrently | Needs locking inside container/node | Depends on host/backend | Depends on CSI/backend |
| Node replaced | Not guaranteed | Bind/local volume may be lost | Depends on backend and topology |
| Backup/restore | Not a backup mechanism | Must configure separately | Must configure snapshots/backups separately |

Tests must run in a production-like environment. Testing on `tmpfs` or a laptop filesystem does not prove NFS, SMB, or CSI volume behavior.

A crucial deployment test is detaching the mount in a test environment while keeping the mount point directory inside the image. Verify the application fails startup due to the missing identity marker and writes no records to the writable layer. Then attach the right volume and verify the application opens the store with the expected identity.

## 26. Pre-Deployment Checklist

- Images contain only code and default configs; runtime data resides on mounted storage.
- `APP_DATA_DIR` is mandatory and explicitly injected per environment.
- No fallback to local directories when mounts are invalid.
- Storage root has a pre-provisioned identity marker.
- Readiness waits for root validation and recovery completion.
- Root filesystem can be read-only; only required paths are mounted writable.
- Temp files are created on the same filesystem as targets.
- Atomic move, `force`, and file locks are verified on the backend.
- UID/GID, permissions, `fsGroup`, and security policies match.
- `emptyDir`/`tmpfs` are never confused with persistent volumes.
- Access modes and writer counts match the concurrency protocol.
- Each environment has its own volume, identity, and backup policy.
- PVC reclaim policies and volume deletion workflows are confirmed.
- Migrations are compatible with the rollback window.
- Backups live in an appropriate failure domain and restore drills have run.
- Metrics exist for capacity, latency, I/O errors, locks, and recovery.

## Conclusion

The layer where an application sees a file does not reveal whether data is durable. Container writable layers are tied to container objects; bind mounts depend on host paths; Docker named volumes have separate lifecycles yet can still be deleted; `tmpfs` and Kubernetes `emptyDir` are ephemeral areas; PVCs/PVs are designed to outlive Pods yet still depend on drivers, backends, and reclaim policies. Trace mounts down to the storage backend, verify store IDs from independent sources, inspect permissions and access modes, and enforce concurrency protocols at the application layer. Backups must be independent of containers/volumes and verified before restoration. Open readiness only after the application confirms it is using the right volume and the right store.
