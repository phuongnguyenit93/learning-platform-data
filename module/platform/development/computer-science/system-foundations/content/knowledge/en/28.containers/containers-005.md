# Bind Mounts, Volumes, and Data Lifecycles Outside Containers

Containers are routinely created, stopped, removed, and recreated during development or deployment. If important data resides only in a container's writable layer, that data can be lost when the container is removed or replaced with a new container. Therefore, applications need a storage location whose lifecycle is independent of the container's lifecycle.

Docker and container platforms provide ways to attach external data to a container's filesystem. Two common mechanisms are **bind mounts** and **volumes**:

- A **bind mount** mounts a specific path on the host machine to a path inside the container.
- A **volume** is a storage area managed by Docker, either named or automatically generated, that can be attached to one or more containers.

Both mechanisms allow data to persist outside the container's writable layer, but they differ in where they are managed, how they are created, portability, access permissions, and operational workflows. Choosing the right storage type preserves data across new deployments, supports backups, and reduces the risk of accidental deletion.

## 1. Why Does Data Need an Independent Lifecycle?

A container is created from an image. An image consists of read-only layers; when running, the container adds its own writable layer. Changes in the container's filesystem are normally written to this layer.

For example, an application writes log files to `/var/log/app.log` or a database writes data pages to `/var/lib/app`. If these paths exist only in the container's writable layer, they are tied to that specific container.

When the container is removed and a new container is created from the same image:

- The image remains.
- The new container gets a fresh writable layer.
- Changes that existed only in the old container's writable layer do not appear in the new container.

This behavior is intentional. Containers are designed to be replaceable and reproducible. Data that must outlive the container must be placed in storage with its own lifecycle.

### 1.1. Image, Writable Layer, and Mounts

    Image (read-only layers)
              |
              v
    Container writable layer
              |
              v
    Filesystem seen inside container

When a mount is attached to a path in the container, that mount supplies the content at the target path. Data written through the mounted path goes to the external storage source outside the container's writable layer.

For example, if a volume is mounted at `/var/lib/app`, application data written to `/var/lib/app` resides in the volume. Other files such as `/tmp/session.txt` may still reside in the writable layer if there is no corresponding mount.

### 1.2. Mounts Obscure Existing Content

When mounting a host directory or volume onto a directory that already has content in the image, the original content at the target path is **obscured** (*obscured*) while the mount exists. The content in the image is not deleted, but the container cannot see it through the mounted path.

For example, the image has `/app/config/default.yml`, yet an empty host directory is bind-mounted to `/app/config`. Inside the container, that directory displays the contents from the host; `default.yml` in the image is obscured.

With a new, empty Docker volume, Docker normally copies existing content at the target location in the image into the volume on first mount, unless an option disables copying. This rule helps a new volume start with the image's default data. Bind mounts do not copy image directory contents back to the host directory; they obscure content at the target location.

## 2. What Is a Bind Mount?

A **bind mount** mounts an existing file or directory on the host to a location inside the container. The mount source is a specific host path; the target is a path in the container's filesystem.

Example:

    Host:      /home/dev/project
                    |
                    | bind mount
                    v
    Container: /workspace

The application in the container reads and writes `/workspace`, while actually working with the contents at `/home/dev/project` on the host.

Bind mounts are commonly used when:

- Developing an application and wanting to edit code on the host and see changes immediately in the container.
- Sharing a configuration directory or certificates from the host.
- Accessing a data directory managed by the host system.
- Passing a specific host path into a container for processing.

### 2.1. Creating a Bind Mount with the Docker CLI

Example using `--mount` syntax:

~~~sh
docker run --rm \
  --mount type=bind,source=/home/dev/project,target=/workspace \
  -w /workspace \
  alpine ls -la
~~~

Fields:

- `type=bind`: the mount type is bind mount.
- `source`: path on the host.
- `target`: destination path in the container.
- `-w`: sets the default working directory for the container process.

On Linux, the `source` path is usually an absolute path on the host. On Docker Desktop, the daemon runs in a virtual machine or integration layer; Docker Desktop handles sharing host paths according to platform settings.

### 2.2. The `-v` Syntax

A bind mount can also be written using `-v`:

~~~sh
docker run --rm \
  -v /home/dev/project:/workspace \
  -w /workspace \
  alpine ls -la
~~~

In `-v` syntax, the separator between `source` and `target` is a colon. This syntax is concise, but can easily be confused with named volumes or relative paths in some shells.

### 2.3. `--mount` vs. `-v` Handling of Nonexistent Paths

With `--mount type=bind`, if `source` on the host does not exist, Docker typically reports an error instead of creating the source directory.

With `-v` for a bind mount, Docker may automatically create the missing source path as a directory on the host. This auto-creation behavior can hide typos in paths and cause the container to run with an unexpectedly empty directory.

In deployment configurations where clarity is important, `--mount` is generally easier to read and catches incorrect source paths sooner.

## 3. Permissions and Characteristics of Bind Mounts

Bind mounts directly share part of the host filesystem. Therefore, access permissions inside the container are tied to host permissions and protection mechanisms.

### 3.1. Read/Write Permissions

By default, bind mounts typically allow reading and writing. If the application only needs to read configuration, attach the mount in read-only mode:

~~~sh
docker run --rm \
  --mount type=bind,source=/etc/myapp,target=/run/config,readonly \
  myapp:latest
~~~

The `readonly` or `ro` option prevents processes in the container from writing through that mount. It does not prevent host processes from modifying the source files, nor does it turn the entire container into a read-only environment.

### 3.2. UID, GID, and File Permissions

On Linux, container processes typically have a UID/GID mapped to the identity the kernel uses to check permissions on the host filesystem. If the UID/GID lacks appropriate permissions, the application may encounter `Permission denied`.

Common situations:

- The host directory is owned by UID 1000, while the container application runs as UID 1001.
- A directory was created by a root process in the container, and an unprivileged application subsequently cannot write to it.
- Docker runs rootless or has user namespace remapping enabled, so UID/GID mapping differs from initial assumptions.
- Parent directories on the host lack the required search/execute permissions.

Do not solve every permission error by running the container as root or running `chmod 777`. Determine the actual UID/GID, directory permissions, and user namespace policy, then grant least-privilege access.

### 3.3. SELinux and Security Labels

On hosts with SELinux, standard Unix permissions may look right while label policies still block container access to a bind mount. Docker supports label options such as `:z` or `:Z` in `-v` syntax on supported environments:

- `z`: labels content so multiple containers can share it under an appropriate label.
- `Z`: applies a private label for a single container.

These options can change security labels on host content. Use them only when you understand SELinux policy and sharing scope; do not apply them arbitrarily to system directories or sensitive data.

### 3.4. Security Risks

Bind-mounting sensitive directories such as `/`, `/etc`, directories containing admin sockets, or host data directories can give the container significant power to affect the host.

A compromised container can modify or delete host files if the mount is writable and the process identity has permission. Therefore:

- Mount only the exact directories the application requires.
- Use read-only when the container does not need to write.
- Avoid mounting the entire host filesystem.
- Do not pass the Docker socket into a container without clear justification; access to the Docker socket is often equivalent to control over the daemon.
- Control UID/GID and MAC policies such as SELinux/AppArmor.

## 4. What Is a Volume?

A **volume** is a storage area managed by Docker and attached to a container. A volume has its own lifecycle, independent of any single container.

With the default `local` volume driver on Linux, data is typically stored in a Docker-managed area, usually under the Docker data directory. However, applications should not rely on that internal physical path; use volume names and Docker commands to manage them.

Volumes are well suited for:

- Database data.
- User-uploaded files.
- Application data that must survive container replacements.
- Data shared across multiple containers on the same host.
- Data managed by external storage plugins or volume drivers.

### 4.1. Creating a Named Volume

Create a named volume:

~~~sh
docker volume create app-data
~~~

Attach it to a container:

~~~sh
docker run -d \
  --name app \
  --mount type=volume,source=app-data,target=/var/lib/app \
  myapp:latest
~~~

The name `app-data` makes the volume easy to identify and manage. When the `app` container is removed, the volume persists unless explicitly deleted.

### 4.2. Viewing and Inspecting Volumes

~~~sh
docker volume ls
docker volume inspect app-data
~~~

`inspect` displays information such as name, driver, labels, and the mountpoint managed by Docker. The mountpoint is an implementation detail of the daemon; applications should manage data via the volume rather than directly manipulating this internal directory.

### 4.3. Attaching a Named Volume with `-v`

~~~sh
docker run --rm \
  -v app-data:/var/lib/app \
  myapp:latest
~~~

When the source part is not a host path but a volume name, Docker interprets it as a volume. Using explicit names avoids confusion between bind mounts and volumes.

## 5. Named Volumes vs. Anonymous Volumes

Docker has two common forms of volumes:

### Named Volume

A named volume has a user-specified name, such as `app-data` or `postgres-data`. Naming helps:

- Reattach the volume to a new container.
- Share the volume between containers when needed.
- Back up and restore by name.
- Clarify the data's role in deployment configuration.

Example:

~~~sh
docker run -d \
  --name database \
  --mount type=volume,source=postgres-data,target=/var/lib/postgresql/data \
  postgres:latest
~~~

### Anonymous Volume

An anonymous volume is created by Docker when volume configuration omits a name, for example:

~~~sh
docker run -d \
  --name worker \
  -v /var/cache/app \
  myapp:latest
~~~

Docker creates a volume with an auto-generated identifier. It may remain after the container stops or is removed, depending on how the container is removed and options used.

Anonymous volumes are useful when data only needs to live for one run or when an image declares `VOLUME`. However, because their IDs are hard to remember and manage, they are easily forgotten. For data meant to be kept long-term, named volumes are usually easier to operate.

### Comparison

| Criterion | Named volume | Anonymous volume |
|---|---|---|
| Name | Chosen by user | Generated by Docker |
| Reattaching to new container | Easy by name | Requires looking up identifier |
| Manageability | Clear purpose, easy to automate | Easy to accumulate unused volumes |
| Best suited for | Data needing a clear lifecycle | Temporary data or image-declared volumes |

## 6. How Do Bind Mounts Differ from Volumes?

| Criterion | Bind mount | Volume |
|---|---|---|
| Data source | Specific path on host | Storage area managed by Docker |
| Source creation | User prepares host path | Docker creates or manages volume |
| Identification | Source path | Volume name or generated ID |
| Development use | Very suitable for sharing source code | Suitable for storing generated data |
| Database use | Possible, but requires managing host paths | Usually a more convenient choice |
| Portability | Depends on host paths and filesystems | Can use drivers or backup/restore workflows |
| Access permissions | Tightly coupled to host path permissions and policies | Still subject to filesystem permissions, but Docker manages the data area |
| Host coupling | High, as it specifies a path directly | Lower at app config level; drivers still depend on infrastructure |

Neither type is universally better. Bind mounts fit when you need to access an exact host path. Volumes fit when you want Docker to manage a storage area with its own lifecycle.

## 7. Container Lifecycle vs. Volume Lifecycle

The key takeaway is that operating on a container does not imply operating on its volume.

| Action | Container | Attached named volume |
|---|---|---|
| `stop` | Stops process | Data remains |
| `start` | Starts same container again | Data remains attached |
| `restart` | Restarts container | Data remains |
| `rm` container | Removes container | Named volume remains |
| Create new container and attach same volume | New container, fresh writable layer | Old data appears via mount |
| `rm` volume | No effect on container if unattached | Deletes data in volume |

### 7.1. Testing Lifecycle with a Named Volume

~~~sh
docker volume create demo-data

docker run --name writer \
  --mount type=volume,source=demo-data,target=/data \
  alpine sh -c "echo persistent-data > /data/message.txt"

docker rm writer

docker run --rm \
  --mount type=volume,source=demo-data,target=/data,readonly \
  alpine cat /data/message.txt
~~~

The `writer` container is removed, yet `message.txt` is still read from `demo-data`. The second container is a brand-new container with its own writable layer, attached to the same volume.

When finished experimenting and the data is no longer needed:

~~~sh
docker volume rm demo-data
~~~

The last command removes the volume and its contents. Make sure the volume no longer holds data you need before running it.

### 7.2. Removing a Container Does Not Automatically Delete All Volumes

Named volumes are normally preserved when removing a container. This is an intentional data-protection behavior.

Anonymous volumes may be kept or deleted depending on how the container is removed:

- `docker rm -v` removes anonymous volumes attached to the container according to Docker rules; named volumes are not deleted by this option.
- `docker run --rm` automatically removes the container when its process exits and also cleans up anonymous volumes attached to that container; named volumes are preserved.
- `docker compose down` by default removes containers and networks managed by Compose, while volumes are kept.
- `docker compose down -v` removes volumes declared in the Compose configuration and anonymous volumes attached to containers; external volumes are not removed by Compose.

Before running cleanup commands, verify exactly which volumes contain data that must be retained.

## 8. Volumes in Docker Compose

Docker Compose lets you declare volumes at the project level and attach them to services. This keeps data configuration alongside deployment definitions.

Example:

~~~yaml
services:
  database:
    image: postgres:latest
    volumes:
      - database-data:/var/lib/postgresql/data

  api:
    image: example-api:latest
    volumes:
      - ./config:/app/config:ro

volumes:
  database-data:
~~~

In this example:

- `database-data` is a named volume managed by Compose within the project scope.
- `./config:/app/config:ro` is a read-only bind mount from the `config` directory relative to the project directory into the container.
- The database writes data to the volume, while the API only reads configuration from the host.

Compose typically prefixes resources it manages with the project name. The actual name may look like `project_database-data`. You can use the `name` property to specify an explicit volume name, or `external` if the volume was created outside the project.

### 8.1. Long Syntax for Bind Mounts

Example:

~~~yaml
services:
  api:
    image: example-api:latest
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

`create_host_path: false` makes Compose fail with an error if the host directory does not exist, rather than silently creating an empty directory. This helps catch path configuration errors.

### 8.2. Using Pre-Existing Volumes Outside Compose

~~~yaml
volumes:
  shared-data:
    external: true
    name: shared-data
~~~

When `external: true` is declared, Compose uses the existing volume and does not manage creating or deleting it as an internal project resource. If the volume does not exist yet, deployment fails with an error.

## 9. Volume Drivers and Remote Storage

Volumes do not have to live on the Docker host's local filesystem. Docker volume drivers can connect to other storage systems depending on the driver and environment:

- Local disks or filesystems.
- NFS or network filesystems.
- Remote block or file storage systems via plugins.
- Storage services supported by infrastructure providers.

Conceptual example:

~~~sh
docker volume create \
  --driver local \
  app-data
~~~

The `local` driver is the common default. Other drivers may require parameters, plugins, credentials, or network configuration.

When using remote storage, evaluate:

- Latency and throughput.
- Fault tolerance of the network and storage backend.
- Locking, caching, and consistency semantics.
- Support for concurrent mounts from multiple hosts.
- Snapshot, backup, and restore policies.
- Data encryption in transit and at rest.

Not every volume driver allows multiple containers across multiple hosts to write concurrently and safely. This depends on the storage type and sharing protocol.

## 10. Bind Mounts, Volumes, and tmpfs

In addition to bind mounts and volumes, Docker supports **tmpfs mounts** on Linux. `tmpfs` data is stored in host memory and is not retained like persistent volumes.

| Mount type | Source | How long does data persist? | Example |
|---|---|---|---|
| Bind mount | Host path | Follows host data lifecycle | Source code, configuration |
| Named volume | Docker-managed area | Until the volume is removed | Databases, uploads |
| Anonymous volume | Auto-named volume | Until cleaned up per lifecycle/removal rules | Auxiliary data declared by image |
| `tmpfs` | Host memory | Until mount/container ends per platform mechanism | Temp files, temporary sensitive data |

`tmpfs` example:

~~~sh
docker run --rm \
  --mount type=tmpfs,target=/run/cache,tmpfs-size=64m \
  alpine sh -c "df -h /run/cache"
~~~

`tmpfs` is not a backup solution or long-term storage. Contents vanish when the container stops or the mount is unmounted.

## 11. Backing Up and Restoring Volumes

Volumes exist independently of containers, yet they do not automatically have backup copies. If the host fails, a local volume can be lost along with the disk. If an operator accidentally removes a volume, data can also be lost.

A data protection process should define:

- Which data needs backups.
- Backup frequency and retention period.
- Recovery Point Objective (RPO).
- Recovery Time Objective (RTO).
- How backups are tested for restorability.
- Who has permission to read, copy, or delete backups.

### 11.1. Backing Up a Volume with Static Data

For a volume containing ordinary files with no processes actively writing, you can mount the volume read-only into a utility container and archive the data to a backup directory on the host.

Example on a Unix-style shell:

~~~sh
docker run --rm \
  --mount type=volume,source=app-data,target=/data,readonly \
  --mount type=bind,source="$PWD",target=/backup \
  alpine \
  tar czf /backup/app-data.tgz -C /data .
~~~

This command creates `app-data.tgz` in the current host directory. Ensure the current directory is shared with Docker Desktop if using Docker Desktop.

### 11.2. Backing Up a Running Database

Do not assume simply running `tar` on the data directory of a live database yields a consistent backup. A database may be writing across multiple related files, updating journals, or flushing checkpoints. A copy taken mid-operation may be unrecoverable.

Better options:

- Use logical or physical backup tools provided by the database.
- Use consistent backup modes, database-coordinated snapshots, or appropriate freeze/quiesce mechanisms.
- Pause writes or stop the service if the workflow allows and downtime is acceptable.
- Verify consistency by test-restoring into an isolated environment.

A filesystem or storage snapshot is not automatically equivalent to an application-consistent backup. Follow the database management system's documentation.

### 11.3. Restoring

Restoring typically involves:

1. Creating the target volume or preparing the storage backend.
2. Stopping or isolating services writing to the target data.
3. Restoring the backup into the volume.
4. Setting proper ownership and access permissions.
5. Starting the service and checking its status.
6. Verifying data at the application level, not just confirming files extracted.

Conceptual example restoring static files from an archive into a volume:

~~~sh
docker volume create app-data-restored

docker run --rm \
  --mount type=volume,source=app-data-restored,target=/data \
  --mount type=bind,source="$PWD",target=/backup,readonly \
  alpine \
  tar xzf /backup/app-data.tgz -C /data
~~~

This example is for static files. For databases, use database-supported restore procedures and verify versions, permissions, configuration, and integrity.

## 12. Migrating Data Between Hosts or Environments

Named volumes are not automatically replicated to other hosts. A volume name is only an identifier within the scope of that Docker daemon or corresponding driver.

To migrate:

1. Choose a backup tool suited to the data type.
2. Create a portable backup with checksums and necessary metadata.
3. Transfer the backup to the target host over a secure channel.
4. Create a new volume or configure the driver on the target host.
5. Restore data and set appropriate permissions.
6. Verify the application before shifting traffic.

Bind mounts depend on host paths. When moving a container to another machine, recreate the path and place the data in the expected location. A configuration using `/home/alice/project` on a dev machine may not exist on a deployment server.

To reduce environment coupling, mount configurations should use variables or deployment-appropriate configs, while avoiding letting untrusted path values determine sensitive mounts.

## 13. Ownership, Container Users, and Volume Initialization

A new volume can receive initial contents from the image directory at the mount target. Owner/group permissions of copied files can affect whether the application runs properly under an unprivileged user.

For example, an image prepares `/var/lib/app` owned by UID 10001. When an empty volume is mounted for the first time, Docker can initialize the volume from the contents at that location. However, if the volume already holds data from a prior run, old data and old permissions may be preserved.

Items to check:

- Which `USER` the container runs as in the image or via runtime override.
- Actual UID/GID of the process.
- Owner/group of data inside the volume or bind mount.
- Search permissions on parent directories.
- User namespace remapping or rootless mode.
- SELinux/AppArmor and additional security policies.

Do not run recursive `chown` on a large host directory without clearly verifying its scope. A wrong command can alter permissions of data outside the container or disrupt other services.

## 14. Designing Storage Paths in an Application

Applications should separate data by purpose and lifecycle:

| Data type | Suggested path | Storage method |
|---|---|---|
| Source code in development | `/workspace` | Bind mount |
| Environment configuration | `/app/config` | Read-only bind mount or secret/config facility |
| Database data | `/var/lib/app` | Named volume or dedicated storage |
| User-uploaded files | `/var/lib/app/uploads` | Named volume or object storage |
| Regenerable cache | `/var/cache/app` | Volume or `tmpfs` depending on need |
| Temporary files | `/tmp` or `/run` | `tmpfs` or ephemeral filesystem |
| Logs | `stdout`/`stderr` or managed log area | Logging driver or logging system |

Not all data belongs in a volume. Logs are usually sent to `stdout`/`stderr` for platform collection via logging drivers. Temp files can live in `tmpfs`. User files and database data require clear retention, backup, and recovery policies.

For large datasets or data shared across many services, object storage or dedicated data services may be more suitable than attaching a shared volume.

## 15. Inspecting and Diagnosing Mounts

Useful Docker commands:

~~~sh
# List containers
docker ps -a

# View container mounts
docker inspect app

# List volumes
docker volume ls

# Inspect volume details
docker volume inspect app-data

# View volumes not currently used by containers
docker volume ls
~~~

When a container cannot read/write data, check in order:

1. Is the mount attached to the exact target path?
2. Does the source exist and contain the expected data?
3. Is it a bind mount or a volume? Is the volume name correct?
4. Is the mount read-only?
5. Do UID/GID and directory permissions allow the operation?
6. Are user namespaces, SELinux, or AppArmor blocking access?
7. Was default image content obscured by the mount?
8. Is the application writing to a different path than the mounted path?
9. Is the volume out of disk space or disconnected from a remote backend?

A "file not found" error can result from mounting an empty directory over a path that held default image data. A "permission denied" error can stem from UID/GID mismatches or security labels. Disappearing data can happen when the application writes to the writable layer instead of the mount.

## 16. Common Operational Mistakes

### 16.1. Writing Data to the Writable Layer

The application writes to `/app/data`, while the volume is mounted at `/var/lib/app`. When the container is replaced, data in `/app/data` is lost with the container. Always verify the actual path the application uses.

### 16.2. Using the Wrong Path in a Bind Mount

A typo in the host path can cause `-v` to create an empty directory. The container starts without the desired configuration or data. Using `--mount` and verifying sources catches such errors early.

### 16.3. Deleting Volumes During Environment Cleanup

Commands such as `docker compose down -v` or `docker volume prune` can delete data no longer referenced by containers. Inspect volumes and verify backups before pruning.

### 16.4. Sharing a Volume Across Multiple Writers Without Coordination

Two containers mounting the same volume does not automatically make concurrent writes safe. Modifying the same file or database without proper locking and synchronization protocols can cause races, corruption, or inconsistent state.

### 16.5. Treating Volumes as Backups

Volumes only decouple data from container lifecycles. They do not protect against disk failure, host crashes, ransomware, accidental deletion, or application bugs. Independent backups and restore tests are still essential.

### 16.6. Using Read-Only Improperly

A read-only mount protects the mounted data source from writes by the container, yet the application may still need a separate directory to write caches or logs. Separate read-only configuration from writable data areas.

## 17. Docker Compose: Complete Example for Application and Database

The following example uses a read-only bind mount for configuration, a named volume for database data, and a separate volume for user uploads:

~~~yaml
services:
  database:
    image: postgres:latest
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: change-this-example-secret
    volumes:
      - database-data:/var/lib/postgresql/data

  api:
    image: example-api:latest
    depends_on:
      - database
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
      - uploads-data:/app/uploads

volumes:
  database-data:
  uploads-data:
~~~

This is an illustrative example, not a complete production configuration. Passwords should not be hardcoded in version-controlled Compose files; use secret facilities or environment-appropriate secret injection. Basic `depends_on` does not guarantee the database is ready to accept connections; applications still need retries or health checks.

Lifecycle:

- `docker compose up` creates containers and volumes if they do not exist.
- `docker compose stop` stops containers; volume data remains.
- `docker compose down` removes containers and networks managed by Compose; volumes normally remain.
- `docker compose down -v` removes volumes scoped to the Compose configuration and related anonymous volumes; check beforehand because data can be lost.

## 18. Containers and Storage in Orchestrators

In orchestration environments such as Kubernetes, storage concepts are represented through objects like PersistentVolume (PV), PersistentVolumeClaim (PVC), and StorageClass. Pods can mount volumes declaratively.

This model shares the same goal: decoupling data lifecycles from container or Pod lifecycles. However, PV/PVC are Kubernetes abstractions, not identical to Docker named volumes. Provisioning, attachment, access modes, and reclaim policies depend on the storage class and CSI driver.

When a Pod is recreated, data can persist if the underlying volume has an appropriate retention policy. Deleting a PVC or PV can trigger reclaim actions depending on configuration, so understand the policy before deleting resources.

## 19. Checklist for Choosing and Operating Storage

Before putting an application into service, answer:

1. Which data must survive container removal?
2. Which data is only regenerable cache or temporary files?
3. Should the data source be a specific host path or a Docker-managed area?
4. Does the container need read/write or read-only access?
5. Which UID/GID owns the data, and under what identity does the process run?
6. Does data need to be shared across multiple containers or hosts?
7. Are consistency guarantees required for concurrent writers?
8. Are backups performed at the filesystem level or using application tools?
9. Have restores and data verification been tested?
10. Which cleanup commands can delete volumes, and who is authorized to run them?

A simple default is often read-only bind mounts for config, named volumes for persistent data, and `tmpfs` for sensitive temporary files. However, the final decision must be based on how the application accesses data, backup requirements, and the deployment platform.

## 20. Common Misconceptions

- **Removing a container does not mean removing named volumes.** The two resources have separate lifecycles.
- **Volumes are not backups.** Volumes can still be lost if the host or storage backend fails.
- **Bind mounts do not copy image data out to the host.** They mount the host path and obscure target contents inside the container.
- **A new empty volume can be initialized with contents from the image target.** This behavior differs from bind mounts.
- **Data is only persistent if the application writes to the mounted path.** Writing to the writable layer by mistake still loses data when the container is removed.
- **Read-only mounts do not make the whole container read-only.** They only restrict writes through that specific mount.
- **Two containers mounting the same volume are not automatically safe for concurrent writes.** Applications still need synchronization and consistency rules.
- **Named volumes do not automatically move with a container to another host.** A shared driver or backup/restore workflow is required.
- **`docker compose down` and `docker compose down -v` have different impacts.** The `-v` option can delete volume data.
- **Anonymous volumes do not always disappear when a container stops.** Know the deletion and cleanup rules of the command being used.

## 21. Self-Check

1. Why can data in the writable layer be lost when a container is removed?
2. How do bind mounts differ from volumes in storage source and management?
3. Why can mounting an empty host directory onto a directory with existing image content cause missing-file errors?
4. How do named volumes and anonymous volumes differ in identification and manageability?
5. What happens to a named volume when running `docker rm container`?
6. How does `docker compose down` differ from `docker compose down -v`?
7. Why does a running database require an application-consistent backup workflow?
8. For what reasons might I/O over a bind mount be denied even when permissions inside the container look correct?
9. When should you use a read-only bind mount, a named volume, or `tmpfs`?
10. Why does sharing one volume between multiple containers not automatically guarantee consistency?
11. Which operational factors must be evaluated for remote volume drivers?
12. Why must you test restoring backups rather than only checking that an archive was created?

Once you can answer these questions, you can distinguish bind mounts, named volumes, anonymous volumes, and `tmpfs`; explain how data flows through mounts; manage data lifecycles independently of containers; configure Compose; and establish safe backup, restore, permission, and cleanup practices.
