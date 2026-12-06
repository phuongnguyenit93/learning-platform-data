# Creating, Attaching, Inspecting, and Removing Named Volumes

## 1. Objectives and scope

A container typically has its own filesystem built from an image and a writable layer. When the container is removed, the writable layer is lost as well. Data that must survive across container recreations—such as database data, uploaded files, indexes, or application state—needs to be stored in an area with a more independent lifecycle.

A Docker volume is a storage mechanism managed by Docker and attached to a path inside a container. A **named volume** has a name assigned by the operator or deployment configuration, allowing it to be referenced again when creating a new container. A volume exists independently of the lifecycle of the container using it; removing the container does not automatically delete the named volume.

This lesson belongs to the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. Named volumes are a way to persist data for container workloads and must be managed as distinct resources.

After this lesson, learners can:

- Explain named volumes and distinguish them from the writable layer, anonymous volumes, bind mounts, and tmpfs.
- Create, list, inspect, and attach named volumes to containers.
- Choose read-write or read-only mode and understand the impact on access permissions.
- Share volumes between containers when the application allows it.
- Inspect data, back up, restore, and manage file ownership.
- Detach and safely remove volumes, avoiding accidental deletion of needed data.

## 2. What is a named volume?

A named volume is a storage area managed by Docker under a specific name. Docker creates and tracks volumes through a volume driver. With the default `local` driver on Linux Docker Engine, data is typically stored under a Docker-managed directory on the host; container users access the data through a mount point inside the container.

For example, a volume named `orders-data` can be attached to the path `/var/lib/orders`:

~~~bash
docker volume create orders-data

docker run -d \
  --name orders-api \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

An application writing to `/var/lib/orders` writes into the volume. When removing the `orders-api` container, creating a new container, and reattaching `orders-data` to the exact path, the data remains intact.

### 2.1. Volume lifecycle independent of the container

~~~mermaid
flowchart TD
    A["docker volume create orders-data"] --> B["Named volume exists"]
    B --> C["Container A attaches volume"]
    C --> D["Application writes data"]
    D --> E["Remove container A"]
    E --> F["Volume still exists"]
    F --> G["Container B reattaches volume"]
    G --> H["Application reads old data"]
    H --> I["docker volume rm orders-data when no longer in use"]
~~~

A volume is created once and can be attached to different containers at different times. Data is only deleted when the volume is removed or the data inside is modified by the application or an administrative action.

### 2.2. Named volumes vs. anonymous volumes

A named volume has a user-specified name:

~~~bash
docker volume create orders-data
docker run -d --name api --mount type=volume,source=orders-data,target=/data app:1.0
~~~

An anonymous volume does not have a user-assigned name; Docker generates a unique identifier when declaring a volume without providing a source:

~~~bash
docker run -d --name api -v /data app:1.0
~~~

Anonymous volumes are useful when an image needs a storage area but the user does not need to reference it by name. For data that needs to be retained and intentionally reattached, named volumes are easier to manage, back up, and share.

### 2.3. Comparing storage types

| Storage Type | Where Data Is Managed | Typical Lifecycle | Suitable Use Cases |
|---|---|---|---|
| Writable layer | Container's writable layer | Tied to the container | Temporary files or changes not needed after container recreation |
| Named volume | Docker volume driver | Independent of the container | Databases, uploads, application data needing persistence |
| Anonymous volume | Docker volume driver, Docker-generated name | Independent, but harder to reference | Image requiring a default storage area |
| Bind mount | Specific path on the host | Managed by the host | Source code, configuration files, or host directories needing sharing |
| tmpfs | Memory on the host, exposed in the container | Temporary, lost when container stops/host reboots | Cache or temporary sensitive data not needing persistent storage |

A named volume is not synonymous with a backup. It helps decouple data from the container lifecycle, but you still need policies for backup, recovery, retention, and access control.

## 3. Creating a named volume

### 3.1. Basic volume creation

Use `docker volume create`:

~~~bash
docker volume create orders-data
~~~

If no driver is specified, Docker uses the default `local` driver. If the volume name already exists, Docker returns that volume name; the command does not create a new copy of the data.

You can attach labels to record metadata for administrative purposes:

~~~bash
docker volume create \
  --label app=orders \
  --label environment=production \
  orders-data
~~~

Labels help filter and identify resources. Do not put secrets or sensitive data in labels because metadata may be exposed through management tools.

### 3.2. Creating a volume with a specific driver

~~~bash
docker volume create \
  --driver local \
  orders-data
~~~

The `local` driver is the default choice for storage managed by the Docker host. Docker also supports volume plugins and other drivers to integrate external storage, depending on the installed environment.

Example creating a volume with a driver provided by a plugin:

~~~bash
docker volume create \
  --driver example-storage-driver \
  orders-shared
~~~

The driver name in the example is a placeholder. The actual driver must be installed, configured, and supported by Docker Engine. When using external storage, understand authentication mechanisms, availability, performance, access permissions, and behavior when a node loses connectivity.

### 3.3. Creating a local volume with mount options

The `local` driver can accept platform-specific options, such as mounting a filesystem or NFS. The syntax depends on the operating system and host configuration. An illustrative example on Linux:

~~~bash
docker volume create \
  --driver local \
  --opt type=nfs \
  --opt o=addr=10.20.0.15,rw,nfsvers=4 \
  --opt device=:/exports/orders \
  orders-nfs
~~~

The example assumes the host has access to the NFS server, the export path exists, and the options are supported. Do not apply this command verbatim to every environment. For remote storage, coordinate with infrastructure administrators to determine mount options, networking, credentials, and recovery policies.

## 4. Listing and inspecting named volumes

### 4.1. Listing volumes

~~~bash
docker volume ls
~~~

You can filter by driver or label:

~~~bash
docker volume ls --filter driver=local
docker volume ls --filter label=app=orders
~~~

The list shows the name and driver. This is the first step to confirm a volume was created and to detect volumes no longer attached to any workload.

### 4.2. Viewing details with inspect

~~~bash
docker volume inspect orders-data
~~~

The output typically contains these fields:

- `Name`: volume name.
- `Driver`: managing volume driver.
- `Mountpoint`: the mount point path reported by Docker on the host.
- `Scope`: management scope, typically local for the local driver.
- `Options`: driver options if any.
- `Labels`: metadata attached to the volume.

You can view only specific fields:

~~~bash
docker volume inspect \
  --format '{{.Name}} {{.Driver}} {{.Mountpoint}}' \
  orders-data
~~~

`Mountpoint` identifies where the driver manages data. Do not manually modify, move, or delete files directly at this path while Docker is managing the volume. With Docker Desktop, rootless mode, or remote drivers, the path may reside inside a VM environment or may not represent a host directory that users can manipulate directly.

### 4.3. Checking which containers are using a volume

~~~bash
docker ps -a --filter volume=orders-data
~~~

You can inspect individual containers to see mounts:

~~~bash
docker inspect orders-api
~~~

In the output, the `Mounts` field indicates source, destination, type, and read/write mode. You can query it directly:

~~~bash
docker inspect \
  --format '{{json .Mounts}}' \
  orders-api
~~~

This inspection command helps confirm the container is attaching the right volume and the right destination path.

## 5. Attaching a named volume to a container

### 5.1. Using the --mount option

The explicit declaration syntax is `--mount`:

~~~bash
docker run -d \
  --name orders-api \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

Parameters:

- `type=volume`: mount type is Docker volume.
- `source=orders-data`: name of the volume to attach.
- `target=/var/lib/orders`: path inside the container.

If the volume does not exist yet, Docker can create a volume with the specified name during container creation. Even so, creating it beforehand with `docker volume create` makes resource management and inspection clearer.

You can declare it read-only:

~~~bash
docker run -d \
  --name report-reader \
  --mount type=volume,source=orders-data,target=/data,readonly \
  report-image:1.0
~~~

The container can only read data through this mount; the application cannot write to the volume at `/data` via the read-only mount. This does not prevent another container attaching the volume in read-write mode from modifying the data.

### 5.2. Using the -v syntax

The short `-v` syntax can also attach a named volume:

~~~bash
docker run -d \
  --name orders-api \
  -v orders-data:/var/lib/orders \
  registry.example.com/team/orders-api:1.0
~~~

Read-only syntax:

~~~bash
docker run -d \
  --name report-reader \
  -v orders-data:/data:ro \
  report-image:1.0
~~~

`-v` is concise and common in Docker examples. `--mount` is more explicit because it separates mount type, source, target, and options into distinct fields; it is also easier to read for complex configurations.

### 5.3. Comparing --mount and -v

| Criterion | --mount | -v |
|---|---|---|
| Syntax | key=value fields | source:target[:options] |
| Explicitness | High, easy to identify type/source/target | Concise |
| Read-only | readonly or ro | :ro suffix |
| Volume options | Can be clearly expressed with mount fields | Uses suffix syntax |
| Readability in complex configs | Generally easier to read | Short string can be harder to parse |

Both can be used with named volumes. For production configurations needing review, `--mount` generally makes the intent clearer.

### 5.4. Target path and existing data in the image

When mounting a volume onto a path that already has data in the image, Docker typically initializes an empty volume by copying existing data at that path into the volume. This mechanism allows the image to provide default data for the volume on first use.

For example, an image has a `/var/lib/orders` directory containing initialization files. When attaching an empty volume to this path, existing contents can be copied into the volume. Subsequent container creations will use the data already present in the volume.

If you do not want Docker to copy contents from the image into an empty volume, you can use the `volume-nocopy` option with `--mount`:

~~~bash
docker run -d \
  --name clean-reader \
  --mount type=volume,source=orders-data,target=/data,volume-nocopy \
  report-image:1.0
~~~

Copy-up behavior and the `volume-nocopy` option must be clearly understood when an image contains sample data or pre-populated directories. Mounting a volume also obscures contents at the target path inside the container; original data in the image is not deleted from the image, but is no longer visible through the mount while the container runs.

## 6. Inspecting data inside a volume

### 6.1. Using the application container

If the application provides data inspection commands, use the application itself to confirm the volume is attached and data reads/writes properly. This approach reflects actual runtime permissions and behavior.

### 6.2. Using a utility container

You can launch a temporary container to view volume contents:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  alpine:3.21 \
  sh -c 'ls -la /data'
~~~

The utility container mounts the volume in read-only mode to avoid accidentally modifying data. The Alpine image in the example needs a shell and `ls` command; if using a minimal image, choose an appropriate inspection tool.

To create a test file on a volume in a lab environment:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data \
  alpine:3.21 \
  sh -c 'date -u > /data/created-at.txt'
~~~

Then read it back:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  alpine:3.21 \
  cat /data/created-at.txt
~~~

If the second container reads the written content, you can confirm the data resides in the volume and exists outside the first container's writable layer.

### 6.3. Do not operate directly on Mountpoint

Docker manages the mount point and may use different namespaces, filesystems, or storage drivers. Do not use a file manager or host commands to modify data directly inside the mount point while the volume is in use by containers. Operate via a container with the volume attached or a backup tool compatible with the driver.

## 7. Ownership and access permissions

### 7.1. Process UID/GID

An application in a container typically runs under a specific UID/GID. If a volume contains files owned by a different UID or the directory lacks write permission, the application may encounter permission denied errors.

You can check the image's user:

~~~bash
docker image inspect \
  --format '{{.Config.User}}' \
  registry.example.com/team/orders-api:1.0
~~~

You can check file permissions using a diagnostic container with `ls -ln` or `stat`. Using numeric UID/GID helps avoid confusion between user names across different images.

### 7.2. Initializing volume permissions

Some database or application images have an entrypoint that initializes the data directory. If explicit permissions need to be created, you can use an init container running with appropriate privileges, after which the application runs non-root.

Example in a lab environment:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,source=orders-data,target=/data \
  alpine:3.21 \
  sh -c 'chown -R 10001:10001 /data && chmod 750 /data'
~~~

Then the application running as UID/GID 10001 can write if permissions and directory structure allow. Do not default to running the application as root just to work around permission issues. For large volumes, `chown -R` can be time-consuming; design ownership at initialization time or use a mechanism suited to the storage driver.

### 7.3. Read-only mounts and in-application permissions

A read-only mount prevents writes through that mount point, but does not replace filesystem file permissions or the application's permissions on other paths. A container can have a read-only volume while still writing to its writable layer or another volume. Clearly define which data paths are permitted to change.

## 8. Sharing a named volume across multiple containers

A named volume can be attached to multiple containers. Example:

~~~bash
docker run -d \
  --name writer \
  --mount type=volume,source=shared-data,target=/data \
  writer-image:1.0

docker run -d \
  --name reader \
  --mount type=volume,source=shared-data,target=/data,readonly \
  reader-image:1.0
~~~

The writer container writes data; the reader only reads. This is a model that works well when one workload produces artifacts and another consumes them.

However, having two containers mount the same volume read-write does not automatically ensure data safety. Consider:

- Whether the application supports concurrent writes from multiple processes.
- File locking, transactions, and consistency.
- UID/GID ownership across images.
- Handling partially written files or crashes.
- Performance and limitations of the filesystem or volume driver.

For databases, do not attach the same data directory read-write to multiple independent database instances if the database system does not support that model. The volume only provides a place to store bytes; data consistency is determined by the application and storage system.

## 9. Backing up and restoring named volumes

### 9.1. Backing up using a utility container

You can use a temporary container with the data volume and a bind mount to a host backup directory:

~~~bash
docker run --rm \
  --mount type=volume,source=orders-data,target=/data,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine:3.21 \
  sh -c 'tar czf /backup/orders-data.tgz -C /data .'
~~~

The command reads data from the named volume and creates an archive file in the current host directory. `source="$PWD"` is an example for Linux/macOS shells; on Windows PowerShell, use an absolute path compatible with Docker Desktop and the shell syntax in use.

File-level backups must ensure data consistency. For a running database, simply tarring the data directory while the database is still writing can produce an inconsistent backup. Use the database's native dump/backup tool or stop/quiesce the workload according to supported procedures before snapshotting files.

### 9.2. Restoring into a volume

Ensure the target volume has been created and old data has been handled according to plan. Example extracting an archive into a volume:

~~~bash
docker volume create orders-data-restore

docker run --rm \
  --mount type=volume,source=orders-data-restore,target=/data \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'tar xzf /backup/orders-data.tgz -C /data'
~~~

After restoring, check files, ownership, and the application's ability to read. If the backup was created under a different UID/GID, you may need to adjust ownership to match the user the application runs as.

### 9.3. Backup policy

A backup plan should specify:

- Which data must be backed up and how frequently.
- Backup retention period and a storage location independent of the source host.
- Encryption, access permissions, and key management.
- How to verify integrity of archives or snapshots.
- Restore procedures and target recovery time.
- How restore tests are conducted periodically.

A volume surviving container removal does not mean data is safe against disk failure, host failure, accidental volume deletion, or application bugs.

## 10. Named volumes in Docker Compose

Compose allows declaring volumes at the project level and referencing them from services:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - orders-data:/var/lib/orders

  report:
    image: registry.example.com/team/report:1.0
    volumes:
      - orders-data:/data:ro

volumes:
  orders-data:
    name: orders-data
~~~

In this example, both services use the same named volume. The report service mounts it read-only. Top-level `volumes` declarations let Compose manage volume resources; `name` specifies the actual volume name instead of a name generated with a project prefix.

You can use an external volume already created outside Compose:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
    external: true
    name: orders-data
~~~

With `external: true`, Compose expects the volume to already exist and does not manage its creation/deletion lifecycle like internal project volumes. If the volume does not exist, deployment will fail with an error.

Common commands:

~~~bash
docker compose up -d
docker compose ps
docker compose down
~~~

`docker compose down` by default deletes containers and networks created by Compose, but preserves named volumes declared in the project. `docker compose down -v` requests deletion of Compose-managed named volumes in the project along with anonymous volumes attached to containers; external volumes are not deleted by Compose. Confirm data is backed up and volumes are not shared before running it.

## 11. Safely removing named volumes

### 11.1. Confirming the volume is no longer in use

Before removing, check the volume and referencing containers:

~~~bash
docker volume inspect orders-data
docker ps -a --filter volume=orders-data
~~~

If containers still reference the volume, stop and remove or update those containers as planned. Stopped containers can still hold references to a volume; therefore, check all containers, not just running ones.

### 11.2. Removing a specific volume

~~~bash
docker volume rm orders-data
~~~

The command only succeeds when the volume is no longer used by any container and the driver allows removal. Removing a named volume deletes the data managed by that volume. Data cannot be recovered simply by recreating a volume with the same name.

### 11.3. Removing unused volumes

You can list volumes first:

~~~bash
docker volume ls
~~~

The prune command deletes volumes not referenced by any container. The `-a` option can include unused named volumes, whereas the default Docker CLI behavior typically limits pruning to unused anonymous volumes:

~~~bash
docker volume prune
docker volume prune --all
~~~

`docker volume prune --all` can delete named volumes that have no container references, including volumes kept for standby or rollback. Review the list, labels, and retention policy before running it. A volume not attached to a container at the moment of inspection is not necessarily deletable data.

### 11.4. Removing a container does not mean removing a named volume

~~~bash
docker rm orders-api
~~~

This command removes the container while keeping the named volume. The `-v` option in `docker rm` can delete anonymous volumes attached to the container; named volumes are not deleted simply because the container is removed. Still, verify the command and specific resources before cleaning up.

## 12. Volume drivers and storage limitations

The `local` driver is suitable for data stored on a single Docker host. When using multiple hosts, local volumes on each host are distinct storage areas; the same volume name does not automatically synchronize data across nodes.

To use shared storage or specialized storage, you may need a volume plugin or platform solution. When choosing a driver, evaluate:

- Which nodes the volume is available on and how data is accessed when workloads move.
- Mount/unmount mechanisms and handling of node disconnections.
- Performance, latency, throughput, and IOPS limits.
- Access permissions, encryption, and authentication.
- Snapshots, backups, replication, and retention.
- Recovery capability when the driver or storage backend fails.

Named volumes provide a mount management interface; they do not inherently provide replication, backups, or high availability. Those features depend on the driver and storage backend.

## 13. Troubleshooting common errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Application reports permission denied | Mismatched UID/GID or volume mode | Check container user and directory permissions |
| Volume is empty despite sample data in image | Volume mount obscures target contents or volume already existed | Check the volume and copy-up behavior |
| Cannot remove volume | A container still references the volume | Use `docker ps -a --filter volume=...` |
| New container does not see old data | Wrong volume attached or mounted to a different path | Check source/target with `docker inspect` |
| Two containers overwrite each other's data | Both mounted read-write but application does not support concurrent access | Design locking, transactions, or data partitioning |
| Volume is missing on another node | `local` driver only stores on the current host | Use shared storage or schedule on the right node |
| Application fails to start after restore | Wrong ownership, permissions, format, or inconsistent backup data | Check logs, permissions, and backup procedure |
| `docker compose down -v` causes data loss | Project volumes were requested to be deleted | Confirm backups and external volumes before running |

When investigating, check in order:

1. Does the volume exist?
2. Is the container attaching the right volume name and target?
3. Is the mount read-write or read-only?
4. Does the process user have read/write permissions?
5. Can the volume driver and node access the storage?
6. Was the data initialized, backed up, or restored properly?
7. Does the application support the current volume sharing setup?

## 14. Hands-on lab: creating, attaching, inspecting, and removing a named volume

This lab uses a volume named `lab-data` and the Alpine image to demonstrate data lifecycle.

### Step 1: create and inspect the volume

~~~bash
docker volume create lab-data
docker volume ls
docker volume inspect lab-data
~~~

Confirm the volume appears in the list and the driver is `local` if using the default Docker Engine.

### Step 2: write data to the volume

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data,target=/data \
  alpine:3.21 \
  sh -c 'echo "persistent container data" > /data/message.txt'
~~~

The container exits after the command, but the named volume still exists.

### Step 3: create another container and read back

~~~bash
docker run --rm \
  --mount type=volume,source=lab-data,target=/data,readonly \
  alpine:3.21 \
  cat /data/message.txt
~~~

The expected output is `persistent container data`. Reading the data from a new container proves the data resides in the volume independently of the container that originally wrote it.

### Step 4: inspect mounts

~~~bash
docker volume inspect lab-data
docker ps -a --filter volume=lab-data
~~~

The container run with `--rm` was deleted upon exiting, so it may no longer appear in the container list. The volume continues to exist until deleted.

### Step 5: remove the volume

~~~bash
docker volume rm lab-data
~~~

If the volume is still referenced by another container, Docker refuses to remove it. In this lab, confirm no containers are using it before running the command.

### Step 6: verify removal

~~~bash
docker volume ls
docker volume inspect lab-data
~~~

The volume is no longer in the list. The inspect command will report that the volume was not found. Data in the volume has been deleted; to use it again, you must create a new volume and restore data if a backup exists.

## 15. Named volume operations checklist

Before putting a volume into a workload, confirm:

- The volume name reflects the application or storage purpose.
- The driver and storage backend fit the runtime environment.
- The target path in the container matches the application configuration.
- Read-write or read-only mount mode is chosen according to need.
- UID/GID and directory permissions allow the process to function properly.
- Copy-up behavior when attaching an empty volume to a directory containing image data is understood.
- There are no multiple writers if the application does not support concurrent access.
- Backups are consistent and restores have been tested.
- Retention keeps data needed for rollback and investigation.
- Volume deletion includes checking for referencing containers.
- Prune commands or `compose down -v` are used only according to approved policy.
- For volumes shared across multiple hosts, the driver and backend provide appropriate availability mechanisms.

## 16. Conclusion

A named volume is a Docker-managed storage area with a stable name so containers can reattach it across multiple recreations. `docker volume create` creates a volume; `docker volume ls` and `docker volume inspect` help inspect it; `docker run --mount type=volume` or `-v` attaches the volume to a path inside the container. It can be mounted read-only, shared across containers, or configured with a volume driver suited to the storage backend.

Named volumes persist after container removal, but do not automatically create backups or guarantee data consistency when multiple processes write simultaneously. You must manage UID/GID, access permissions, backup/restore, and retention according to application requirements. Before removing a volume, verify it is no longer referenced by any container and the data is no longer needed; `docker volume rm`, `docker volume prune`, and `docker compose down -v` can cause data loss.

Good named volume management separates data from the container lifecycle, supports workload replacement, and preserves application state. Creation, attachment, inspection, backup, and removal procedures must be performed intentionally so data remains persistent, properly permissioned, and recoverable when needed.
