# Distinguishing Writable Layer, Named Volume, Bind Mount, and tmpfs

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, this lesson explains the four places commonly used to store container data: the container's writable layer, Docker-managed named volumes, bind mounts pointing to a host path, and tmpfs mounts using temporary memory. Each type has a different lifecycle, management model, performance profile, and access scope.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as how containers differ from virtual machines. When deploying an application, you need to decide which data exists only for a single run, which data must survive container replacement, which data needs to be shared with the host, and which data only needs to reside temporarily in memory.

## 1. Four places to store data in a container

A container typically has a filesystem built from read-only image layers and a dedicated writable layer for that container. In addition, Docker can attach storage from outside the writable layer to a path inside the container.

```mermaid
flowchart TB
    subgraph C[Container filesystem view]
        APP[Application reads/writes at /app or /data]
        MNT[Mount point inside container]
        WL[Container writable layer]
        APP --> MNT
        APP --> WL
    end
    IMG[Read-only image layers] --> WL
    VOL[Docker-managed named volume] --> MNT
    BIND[Path on host] --> MNT
    TMP[Temporary tmpfs mount] --> MNT
```

| Storage Type | Where Data Is Stored | Persists After Container Removal? | Suitable For |
|---|---|---|---|
| Writable layer | Container-specific writable layer managed by the storage driver | No; deleted along with the container | Temporary files, short-lived changes, experimentation |
| Named volume | Storage area managed by Docker independently of the container | Yes, until the volume is removed | Databases, application data that needs long-term persistence |
| Bind mount | A specific path on the host filesystem | Yes, because the data resides on the host | Source code, configuration, data shared directly with the host |
| tmpfs | Temporary filesystem in the host/runtime environment's memory | No; data is lost when the container stops or the mount is unmounted | Temporary cache, intermediate files, short-lived data |

The deciding factor is the data lifecycle. The writable layer and tmpfs are tied to the container or run. Named volumes and bind mounts decouple data from the container lifecycle, but they differ in how they are managed and where the data resides.

## 2. The container writable layer

### 2.1. How it works

Images are organized into read-only layers. When creating a container, Docker creates a dedicated writable layer on top of the image layers. The container sees a unified filesystem; write, modify, or delete operations are stored in the writable layer according to the storage driver's mechanism.

With copy-on-write storage drivers such as OverlayFS, when a process modifies a file that originally resides in a read-only layer, the driver can copy that file up to the writable layer before applying changes. This operation is commonly called copy-up. Deleting a file in a lower layer is represented by metadata such as a whiteout so that the file no longer appears in the container's filesystem view.

```mermaid
flowchart TB
    VIEW[Unified filesystem seen by the application]
    W[Container writable layer]
    L3[Image layer 3 - read-only]
    L2[Image layer 2 - read-only]
    L1[Image layer 1 - read-only]
    VIEW --> W
    W --> L3
    L3 --> L2
    L2 --> L1
```

The application does not need to know which layer a file comes from. However, when writing data, the storage driver must process the writable layer and may incur copy-up overhead. Therefore, the writable layer is usually not the optimal choice for write-heavy workloads or data that needs to be managed independently.

### 2.2. Data lifecycle

Changes in the writable layer persist when the same container is stopped and started again. However, when the container is removed, the writable layer is deleted along with it. Creating a new container from the same image creates a new writable layer and does not automatically inherit changes from the old container.

Example:

```bash
docker run -d --name temp-app alpine:3.21 sleep infinity
docker exec temp-app sh -c 'echo hello > /tmp/note.txt'
docker stop temp-app
docker start temp-app
docker exec temp-app cat /tmp/note.txt
```

The file still exists because the old container was only stopped and restarted. After removing the container:

```bash
docker rm -f temp-app
```

That container's writable layer and `/tmp/note.txt` file are deleted. Creating a new container from `alpine:3.21` will not contain this file.

### 2.3. When to use the writable layer?

The writable layer is suitable for temporary data or changes that do not need to be retained after the container is replaced, for example:

- Temporary files created while processing a request.
- Small caches that are only meaningful within the instance lifecycle.
- Files created during experimentation or in disposable environments.
- Temporary metadata that the application can regenerate.

Do not store databases, user uploads, reports that must be retained, or unique business data in the writable layer. If data needs to survive container recreation, use an appropriate volume or bind mount.

## 3. Named volume

### 3.1. What is a named volume?

A named volume is a storage area managed by Docker and given a name. The volume has a lifecycle independent of the container. Docker decides the physical storage location and how the volume is attached to the container; the application only interacts with the mount path inside the container.

Create a volume:

```bash
docker volume create orders-data
```

Attach the volume to a container:

```bash
docker run -d \
  --name orders-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=orders-data,dst=/var/lib/postgresql/data \
  postgres:16
```

In this example, PostgreSQL writes data to `/var/lib/postgresql/data` inside the container. Docker maps this path to the named volume `orders-data`. When the container is removed and recreated with the same volume, the data can still be used.

### 3.2. Lifecycle and management

A volume is not automatically removed when a container is removed with `docker rm`. You can list and inspect volumes:

```bash
docker volume ls
docker volume inspect orders-data
```

Remove the volume when you are certain the data is no longer needed:

```bash
docker volume rm orders-data
```

The prune command can delete volumes that are no longer referenced by any container. Since this operation can cause data loss, check the volume list and backup policy before executing it.

### 3.3. Volume drivers

By default, Docker uses the local volume driver to manage data on the Docker Engine host. Other volume drivers or plugins can be used to integrate external storage, depending on the platform and configuration. For example, an organization might use network storage or a centrally managed storage solution.

Named volumes help decouple the application from a specific physical path. Docker Desktop on Windows/macOS runs Linux containers inside a Linux VM; local volumes are typically stored in storage managed by Docker Desktop inside the VM, and do not necessarily appear directly as a project directory on the host filesystem.

### 3.4. New volumes and existing data in an image

When attaching an empty named volume to a directory in a container image that already contains data, Docker can by default copy the existing contents of that directory into the volume. This mechanism helps initialize a new volume with the image's default data.

If you do not want an empty volume to receive contents from the target directory, you can use the `volume-nocopy` option with the `--mount` syntax:

```bash
docker run --rm \
  --mount type=volume,src=empty-data,dst=/app/data,volume-nocopy \
  alpine:3.21 ls -la /app/data
```

This option is useful when the application needs to initialize the volume itself or when you do not want image contents copied into the volume. Remember that after mounting, the contents at the mount point are served from the volume; the application sees the volume's data instead of the contents underlying the mount point in the image.

## 4. Bind mount

### 4.1. What is a bind mount?

A bind mount attaches a specific path from the host filesystem to a path inside the container. Docker does not manage the lifecycle of the source path's contents; the files actually reside on the host.

For example, mounting the project's `./config` directory into `/app/config`:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/config",dst=/app/config,readonly \
  example/api:1.0
```

The source path must be an absolute path. The example above uses POSIX shell syntax; in PowerShell, you can use the corresponding absolute path, such as `${PWD}/config`.

### 4.2. Directly shared data

If a container writes to a writable bind mount, the changes appear on the host filesystem. Conversely, files created or modified on the host can also be seen inside the container.

This is useful for application development:

```bash
docker run --rm -it \
  --mount type=bind,src="$(pwd)",dst=/workspace \
  -w /workspace \
  node:22-alpine sh
```

The container can read source code from the host and run development tools. When editing files on the host, the mounted content can be updated so the container sees the changes, depending on the operating system and Docker Desktop's file sharing mechanism.

### 4.3. Read-only bind mount

If the container only needs to read configuration files, mount it read-only:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/config",dst=/app/config,readonly \
  example/api:1.0
```

Read-only mode helps prevent container processes from writing through that mount. It does not prevent processes from having write permissions to other locations in the container filesystem or to other separately configured mounts.

### 4.4. The source path must exist

With `--mount type=bind`, Docker typically returns an error if the source path on the host does not exist. The `-v /host/path:/container/path` syntax behaves differently: if the source is a directory that does not exist yet, Docker may automatically create that directory on the host. This difference can produce unexpected empty directories when a path is mistyped.

Example using `-v`:

```bash
docker run --rm \
  -v "$(pwd)/config:/app/config:ro" \
  example/api:1.0
```

With the `--mount` syntax, fields are explicitly named, making it easier to read and less prone to ordering mistakes. With `-v`, you must accurately distinguish `source:destination:options`.

## 5. tmpfs mount

### 5.1. What is tmpfs?

tmpfs is a temporary filesystem stored in system memory. Docker can attach tmpfs to a container so the application can read/write temporary data at a path without placing that data in the container's writable layer or a named volume.

Example:

```bash
docker run --rm \
  --mount type=tmpfs,dst=/run/cache,tmpfs-size=64m,tmpfs-mode=1777 \
  alpine:3.21 sh -c 'echo temporary > /run/cache/item && cat /run/cache/item'
```

A tmpfs mount is useful for temporary caches, intermediate files, sockets, or data needed only while the container is running. When the container stops and the mount is detached, tmpfs data is not retained like a named volume.

### 5.2. Limits and options

You can set a size limit and mode for tmpfs. Example with the `--tmpfs` option:

```bash
docker run --rm \
  --tmpfs /run:rw,noexec,nosuid,size=64m \
  alpine:3.21 sh
```

Common options include:

- `size`: maximum size limit of the mount.
- `mode`: default permissions of the mount directory.
- `ro` or `rw`: read-only or read/write mode if supported in the configuration.
- `noexec`: prevents executing files on the mount.
- `nosuid`: ignores set-user-ID/set-group-ID bits on the mount.

tmpfs uses system memory and can be affected by memory pressure. On Linux, tmpfs data can be paged out to swap depending on host configuration; therefore, tmpfs should not be treated as an absolute guarantee that bytes will never touch a storage device. If secrets need protection, you must combine access controls, encryption, secret management, and system policies.

Docker's tmpfs mount is supported for Linux containers. On Docker Desktop, Linux containers run in a Linux VM; tmpfs resources belong to that Linux environment and still consume memory allocated to the VM.

## 6. Mount points obscure existing contents

When mounting a volume, bind mount, or tmpfs onto a path, the data provided by the mount obscures the contents originally located at that path in the image. The underlying contents are not deleted from the image; they simply are not visible in the filesystem view while the mount is attached.

For example, an image has the file `/app/config/default.yml`. If you bind mount an empty host directory onto `/app/config`, the application will not see `default.yml` inside the image because the mount has obscured that directory.

With an empty named volume, Docker has special initialization behavior: by default, it may copy initial contents at the mount point into the volume. Once the volume has contents, data in the volume obscures the underlying contents. You can disable this initial copy operation using `volume-nocopy`.

When an application suddenly cannot find a configuration file after adding a mount, check the mount point before concluding the image is missing the file.

## 7. Comparison by lifecycle, performance, and management

| Criterion | Writable Layer | Named Volume | Bind Mount | tmpfs |
|---|---|---|---|---|
| Who manages the data location? | Storage driver/container runtime | Docker or volume driver | Host administrator | Kernel/runtime |
| Persists when stopping/starting the same container? | Yes | Yes | Yes | While mount exists; data is lost when container stops/mount is detached |
| Persists when removing the container? | No | Yes, unless the volume is removed | Yes, because files reside on the host | No |
| Shared across multiple containers? | Not directly; each container has its own writable layer | Can attach the same volume to multiple containers | Can mount the same host path into multiple containers | Mount scope is tied to the container; requires separate configuration if sharing is needed |
| Direct host access? | Inconvenient and dependent on storage driver | Should not directly access Docker's internal directories | Yes, because the source is a host path | Not as a persistent directory on the host |
| Performance | Has storage driver and copy-up overhead depending on workload | Usually well-suited for application data; performance depends on driver/backend | Close to host filesystem, but depends on file-sharing layer | Fast memory access speed, limited by RAM |
| Suitable data | Temporary changes within an instance | Databases and data that needs to be kept | Source code, configuration, host files needing sharing | Cache, scratch data, and temporary files |

There is no single best mount type for every application. Choose based on where the data needs to reside, who needs access, and how backup/recovery is designed.

## 8. Using named volumes for databases

Databases need data to survive container replacement. Named volumes are a common choice because Docker manages the location and separates the data from the writable layer.

```bash
docker volume create postgres-data

docker run -d \
  --name postgres-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=postgres-data,dst=/var/lib/postgresql/data \
  postgres:16
```

After the database starts and creates data, you can remove the container and create a new one with the same volume:

```bash
docker rm -f postgres-db

docker run -d \
  --name postgres-db \
  -e POSTGRES_PASSWORD=change-me \
  --mount type=volume,src=postgres-data,dst=/var/lib/postgresql/data \
  postgres:16
```

The new container reuses the data in `postgres-data`. This does not replace backups. If the volume is deleted, the host filesystem is corrupted, or bad data is written, the volume alone may not be enough to recover. Databases require consistent backups, restore testing, and a dedicated recovery plan.

## 9. Using bind mounts for source code and configuration

Bind mounts are often useful in development environments:

```bash
docker run --rm -it \
  --mount type=bind,src="$(pwd)/src",dst=/workspace/src,readonly \
  --mount type=bind,src="$(pwd)/config",dst=/workspace/config,readonly \
  -w /workspace \
  example/dev-tools:1.0 sh
```

The container can read source code and configuration from the host without rebuilding the image after every file edit. If a tool needs to write output, mount a separate output directory with read/write permissions rather than opening write permissions on the entire source tree or sensitive directories.

On Docker Desktop, bind mounts pass through a filesystem sharing layer between the Windows/macOS host and the Linux VM. Performance can differ from a Linux filesystem residing directly inside the VM. For projects with many small files or frequent builds, evaluate the source location and the file-sharing mechanisms supported by Docker Desktop.

## 10. Using tmpfs for temporary data

An application may need a temporary directory to process uploaded files or intermediate caches. If the data does not need to be retained after the container stops, tmpfs may be appropriate:

```bash
docker run --rm \
  --tmpfs /tmp/work:rw,noexec,nosuid,size=128m \
  example/processor:1.0
```

A size limit helps control memory usage. `noexec` and `nosuid` add constraints to the mount, but do not replace other security measures. The application still needs to handle running out of tmpfs space or hitting memory limits.

Do not use tmpfs for data that needs to be retained after the container stops, such as confirmed uploaded files, database data, or reports that need to be downloaded later.

## 11. Declaring storage in Docker Compose

Compose allows declaring named volumes at the top level and attaching them to services:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
      - type: volume
        source: api-data
        target: /var/lib/api
    tmpfs:
      - /run:rw,noexec,nosuid,size=64m

  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  api-data:
  db-data:
```

In this example:

- `./config` is a bind mount from the project directory on the host, read-only inside the container.
- `api-data` is a named volume managed by Docker and attached to `/var/lib/api`.
- `/run` is a tmpfs mount for temporary data.
- `db-data` stores PostgreSQL data independently of the database container's lifecycle.

Compose creates and manages the declared volumes when deploying the project. Physical names are typically prefixed with the project name, unless configured otherwise via explicit names or external volumes. When tearing down a stack, be clear about the command and options you are using: standard `docker compose down` preserves named volumes; `docker compose down -v` removes Compose-managed named volumes within the project scope and can cause data loss.

## 12. Backup, restore, and data lifecycle

Named volumes exist independently of containers, but they are not automatically backups. Bind mounts reside on the host, but can also be lost if the host fails or a user deletes files. The writable layer and tmpfs are fundamentally not designed as persistent storage.

Some principles:

- Identify which data is primary data and which can be regenerated.
- Back up volumes in an application-consistent manner; databases typically require database-level backup tools or consistent snapshots.
- Test restores periodically, not just whether backup files exist.
- Protect backups with appropriate access permissions and encryption.
- Document which volume belongs to which application and who is responsible for removing it.
- Do not run `docker volume prune` or `docker compose down -v` without confirming the data can be deleted.
- When migrating environments, determine how to export/import or use a storage backend that supports data sharing.

For local named volumes, you can use a temporary container to package data into a backup file, but you must understand file permissions, consistency, and the target file location on the host. Example illustrating backing up a volume when the application is stopped or data is in a consistent state:

```bash
docker run --rm \
  --mount type=volume,src=postgres-data,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backup",dst=/backup \
  alpine:3.21 \
  tar -czf /backup/postgres-data.tgz -C /source .
```

This is an example of file-level copying at the filesystem layer. For a running database, do not treat directly tarring a volume as a consistent backup without a proper freeze/snapshot procedure. Use the database's native backup tool or a supported snapshot method.

## 13. Security when mounting data

Mounts can significantly expand the scope of data a container can access. Apply least privilege:

- Prefer read-only bind mounts when the container only needs to read configuration or source code.
- Do not mount sensitive host directories such as home directories, SSH keys, the Docker socket, or system directories without a clear requirement.
- Use separate named volumes per application or per data type to reduce unnecessary sharing.
- Run applications as a non-privileged user and set appropriate ownership/permissions on volumes.
- Limit the size of tmpfs and writable mounts to prevent unexpected resource consumption.
- Do not store secrets in image layers or committed configuration files; use the platform's appropriate secret mechanism.
- Check permissions on backups and volumes because they may contain sensitive business data.

A read-only mount only restricts writing through that mount. It does not turn a container into an absolute sandbox and does not replace user controls, capabilities, namespaces, or Docker daemon access controls.

## 14. Common errors and troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Data disappears after recreating the container | Data was written to the writable layer | Move data that needs to be kept to a named volume or bind mount |
| Files in the image disappear after mounting | The mount obscures contents at the mount point | Check the destination path and volume/bind source contents |
| Named volume still retains data after removing the container | Volumes have an independent lifecycle | Check `docker volume ls` and only remove the volume once confirmed |
| Bind mount creates an unexpected empty directory | Using `-v` with an incorrect or nonexistent source path | Check the host path; consider `--mount` to get an error when the source does not exist |
| Container cannot write to the volume | Mismatched UID/GID or permissions | Check the user running the application, directory ownership, and mode |
| Container sees host files but updates do not appear as expected | Incompatible file-sharing mechanism, cache, or file watcher | Check Docker Desktop file sharing and how the application watches files |
| tmpfs runs out of space | Small size limit or application writes too much | Check `df -h`, application logs, and size configuration |
| Database fails to start after changing volumes | Incompatible volume data, wrong permissions, or invalid data structure | Check database logs, version, ownership, and backups before modifying data |
| Data lost after `compose down -v` | The `-v` option deletes the project's named volumes | Restore from backup; confirm deletion policy before using `-v` |

Useful inspection commands:

```bash
docker inspect app-container --format '{{json .Mounts}}'
docker volume ls
docker volume inspect app-data
docker exec app-container df -h
docker exec app-container mount
```

If the image lacks `df`, `mount`, or a shell, use an appropriate diagnostic container or inspect the mount configuration from Docker Engine using `docker inspect`.

## 15. Choosing a storage type by scenario

| Scenario | Typically Suitable Choice | Reason |
|---|---|---|
| Database needing data to persist across deployments | Named volume or persistent storage driver | Decouples data from the container instance |
| Source code in a development environment | Bind mount | Edit on the host and see changes in the container |
| Read-only configuration files | Read-only bind mount or baked into the image | Restricts the container from modifying configuration |
| Regenerable cache needing fast access | tmpfs or a dedicated cache service | Temporary data, does not need to persist after stopping |
| Temporary files during request processing | tmpfs or temporary directory in writable layer depending on needs | Does not need long-term storage |
| Artifacts needing to survive container replacement | Named volume or object/storage service | Data exists independently of the container |
| One-off experimentation, disposable data | Writable layer | Simple, no need to create separate storage |

Before choosing, determine: whether data needs to survive container removal; whether the host needs direct access; whether multiple containers need to share it; what capacity and performance are needed; and how backups and access permissions are managed.

## 16. Conclusion

The writable layer stores changes specific to one container and is deleted along with that container. Named volumes are managed by Docker, decoupled from the container lifecycle, and suited for application data that must be retained. Bind mounts connect a specific path on the host into the container, suited for shared source code and configuration. tmpfs provides a temporary in-memory filesystem for data that does not need to exist after the container stops.

Understanding data lifecycles and how mounts obscure existing contents helps you choose the right place to store data, avoid data loss during deployments, control access permissions, and design backup/restore strategies. Use storage according to actual data requirements rather than defaulting to writing everything into the container's writable layer.
