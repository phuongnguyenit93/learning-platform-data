# Declaring VOLUME and Its Storage Impact When Running Images

In the **Writing Dockerfiles and Startup Configuration** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. In a Dockerfile, the `VOLUME` instruction marks a path in the image filesystem as designated for data managed outside the container's writable layer.

`VOLUME` affects how Docker creates and attaches storage when a container is created. If the operator does not specify a mount for that path, Docker typically creates an anonymous volume. If runtime configuration specifies a named volume or bind mount, the specified mount is attached to that path. Data in a volume has a lifecycle independent of the container's writable layer, so it can persist after the container is removed.

Understanding `VOLUME` properly helps design images with clear data locations, choose suitable mount types, avoid data loss during container replacements, and establish verifiable backup/restore procedures.

## 1. What does `VOLUME` do in a Dockerfile?

`VOLUME` declares one or more paths as data mount points. JSON syntax is generally recommended:

```dockerfile
VOLUME ["/var/lib/app"]
```

Multiple paths can be declared:

```dockerfile
VOLUME ["/var/lib/app", "/var/log/app"]
```

This instruction records volume metadata in the image configuration. It does not specify a host directory, assign a volume name, select a volume driver, or create a backup. Those choices are made when creating or running a container via the Docker CLI, Compose, or an orchestrator.

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
RUN useradd --system --uid 10001 app \
    && mkdir -p /var/lib/orders \
    && chown -R app:app /var/lib/orders

COPY --chown=app:app orders-api.jar /app/app.jar

VOLUME ["/var/lib/orders"]

USER app
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This image marks `/var/lib/orders` as a mount point for application data. When creating a container, an operator can attach a named volume, bind mount, or let Docker automatically create an anonymous volume.

### `VOLUME` is not a build-time mount instruction

A Dockerfile is processed during the build to create an image. `VOLUME` declares a mount point in image metadata; the actual volume is created or mounted when the container is created. This instruction does not mount a host directory into the image and does not dictate where data resides on the host.

Therefore, syntax like `VOLUME /host/path:/container/path` cannot be used to declare a bind mount. Mapping a host path must be done at runtime, for example:

```bash
docker run --mount type=bind,src="$(pwd)/data",dst=/var/lib/orders my-orders-api:1.0
```

### Note on writing data during the build

Do not rely on `RUN` steps after `VOLUME` to populate default data inside the mount point. Per Dockerfile semantics, changes made inside a volume location after `VOLUME` is declared may not persist in the image. If the image needs initial seed content for the volume, prepare that content before the `VOLUME` instruction and verify copy-up behavior when the container is created.

Example:

```dockerfile
FROM alpine:3.20

RUN mkdir -p /var/lib/app \
    && printf 'initial configuration\n' > /var/lib/app/default.txt

VOLUME ["/var/lib/app"]
```

When Docker creates an empty volume at this mount point, existing image content at that path is normally copied into the volume by default copy-up behavior. Copying initial content can be disabled using the `volume-nocopy` option on appropriate mounts.

## 2. How do writable layers and volumes differ?

A container created from an image gets its own writable layer. Filesystem changes not directed to an external mount are normally written to this layer. When the container is removed, the writable layer is also deleted. A volume is storage managed by Docker, attached into the container filesystem, existing independently of the writable layer.

```mermaid
flowchart TD
    A[Image: read-only layers] --> D[Filesystem visible inside container]
    B[Container writable layer] --> D
    C[Volume mounted at /var/lib/app] --> D
    D --> E[Application reads and writes files]
    B --> F[Lost when container is removed]
    C --> G[Persists independently per volume lifecycle]
```

| Criterion | Writable layer | Volume |
| --- | --- | --- |
| Storage location | Container's private write layer | Storage managed by the engine or volume driver |
| Lifecycle | Tied to the container | Independent of the container |
| Shared across containers | Not the intended use | Can be attached to multiple containers |
| Performance | Depends on storage driver and write layer | Generally better suited for frequent writes |
| Backup | Often hard to isolate from container state | Can be backed up with appropriate tools |
| Data after container removal | Deleted with the container | Normally remains until the volume is removed |

Volumes fit data that must survive container updates or replacements—such as databases, uploaded files, search indices, or application state. The writable layer suits transient changes during a container's lifetime, like regenerable cache files or throwaway test data.

## 3. What happens when creating a container from an image with `VOLUME`?

When Docker creates a container from an image declaring `VOLUME` and the operator specifies no other mount at that path, Docker creates an anonymous volume and mounts it at the mount point. Each new container may receive its own anonymous volume. The volume name is usually a long auto-generated identifier from Docker.

If the operator specifies a named volume or bind mount at the same path, that specified mount is used. This allows the same image to be deployed with different storage choices depending on the environment.

### Existing content at the mount point: copy-up

When a new, empty volume is mounted onto a container directory that already contains files in the image, Docker copies the initial content from the image into the volume by default. This mechanism is commonly called copy-up. After mounting, the application sees content from the volume; underlying image content beneath the mount point is obscured.

For example, the image has `/var/lib/app/default.json`. When an empty volume is mounted at `/var/lib/app`, Docker copies that file into the volume before the application process uses it. Subsequent runs reusing the same named volume will see the data already stored in the volume, even if a newer image contains a different default file.

To mount an empty volume without copying content from the image, use `volume-nocopy`:

```bash
docker run -d \
  --name app-empty-data \
  --mount type=volume,src=app-data,dst=/var/lib/app,volume-nocopy \
  my-app:1.0
```

This option is useful when the application initializes its data directory itself and you do not want existing image content copied into the volume. Check whether the application expects default files or directories before using it.

### Mounts obscure existing content at the destination

When mounting a volume or bind mount over a path, existing content at that path inside the container is hidden while the mount is active. The underlying data remains in the image or writable layer, but the application cannot see it through the mount point.

This can cause confusion when mounting an empty host directory onto `/usr/share/nginx/html`: the sample website in the Nginx image becomes hidden and the server may return empty content or errors. Verify source contents before mounting.

## 4. Anonymous volumes and named volumes

Docker supports two common types of volumes.

### Anonymous volumes

Anonymous volumes are created automatically by Docker without a user-assigned name. They are typically created when an image declares `VOLUME` yet the container is launched without an explicit volume for that mount point.

Example:

```bash
docker run -d --name app-auto-volume my-app:1.0
```

If the image declares `VOLUME ["/var/lib/app"]`, Docker creates an anonymous volume and mounts it at that path. You can inspect the volume name using:

```bash
docker inspect app-auto-volume --format '{{json .Mounts}}'
docker volume ls
```

Anonymous volumes can outlive container removal. Standard `docker rm` does not automatically remove volumes; `docker rm -v` removes anonymous volumes attached to that container. With `docker run --rm`, Docker automatically cleans up anonymous volumes attached to the container when it is removed. Verify cleanup command behavior before running on data you need to keep.

Anonymous volumes are handy when an automatic mount point or temporary per-run storage is needed. However, because names are auto-generated, locating and reusing them across deployments is less clear.

### Named volumes

Named volumes have names chosen by the operator, making them easy to reference in commands and deployment configurations. Create a volume:

```bash
docker volume create orders-data
```

Attach the volume to a container:

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.0
```

Or use the shorthand syntax:

```bash
docker run -d \
  --name orders-api \
  -v orders-data:/var/lib/orders \
  my-orders-api:1.0
```

If the named volume does not exist yet, Docker can create it when the container is created with suitable mount syntax. Running `docker volume create` beforehand makes preparation and inspection clearer.

Named volumes fit data that must persist across container replacements, need stable names, and must be managed independently. However, a volume is not automatically a backup; operators still need backup, verification, and restore workflows.

## 5. `VOLUME` and mount types when running containers

The `VOLUME` instruction in the image marks a mount point. At container runtime, the operator can choose a named volume, an anonymous volume, or a bind mount.

| Mount type | Example | Data location | Purpose |
| --- | --- | --- | --- |
| Named volume | `orders-data:/var/lib/orders` | Docker volume store or driver-managed backend | Persistent data, easy to manage by name |
| Anonymous volume | Auto-created from `VOLUME` or unnamed mount | Docker volume store | Automatic mount without naming |
| Bind mount | `./data:/var/lib/orders` | Specific path on the host | Share files between host and container |
| tmpfs | `type=tmpfs` | Host/kernel memory, non-persistent | Temporary data kept off persistent storage |

### Named volume with `--mount`

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.0
```

`--mount` explicitly specifies mount type, source, and destination. For volumes, options like `volume-nocopy` can be added when needed.

### Bind mount with `--mount`

```bash
mkdir -p ./local-orders-data

docker run -d \
  --name orders-api-dev \
  --mount type=bind,src="$(pwd)/local-orders-data",dst=/var/lib/orders \
  my-orders-api:1.0
```

A bind mount attaches a host path directly into the container. It is useful during development or when manipulating files from the host, though it depends on host paths and permissions. With `--mount`, Docker typically reports an error if the source path does not exist; `-v` may auto-create the source directory in certain cases, so `--mount` catches wrong paths more reliably.

### Read-only mounts

If an application only needs to read data, a volume or bind mount can be attached in read-only mode:

```bash
docker run --rm \
  --mount type=volume,src=orders-data,dst=/var/lib/orders,readonly \
  my-report-tool:1.0
```

Read-only mode reduces the risk of a process accidentally modifying data. It does not replace OS permissions and does not protect the volume from deletion or changes performed by administrators on the host.

## 6. `VOLUME` in Compose

Docker Compose lets you declare mounts and volume lifecycles alongside services. Example:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

Compose creates or reuses the named volume `orders-data` and mounts it at `/var/lib/orders` in the `api` container. The volume is placed in project scope using a default name generated by Compose unless an explicit name is configured.

You can declare bind mounts for source code or config files:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - ./config:/app/config:ro
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

In this example, `./config` is a read-only bind mount; `orders-data` is a named volume. The two mount types have different lifecycles and storage locations.

### External volumes

If a volume is created and managed outside the Compose project, declare it as external:

```yaml
services:
  api:
    image: my-orders-api:1.0
    volumes:
      - shared-orders-data:/var/lib/orders

volumes:
  shared-orders-data:
    external: true
    name: orders-data
```

Compose uses the existing `orders-data` volume and does not create or manage its deletion as a project-internal volume. Create the volume beforehand with `docker volume create orders-data` and manage it under a separate workflow.

### Cleaning up volumes with Compose

```bash
# Stop and remove project containers/networks while keeping named volumes
docker compose down

# Also remove named volumes declared in the project
docker compose down -v
```

The `-v` flag can delete persistent data. Never run this command if volumes contain data you need to preserve. External volumes are not removed by Compose as part of project teardown.

## 7. Volume data persists across the container lifecycle

A primary benefit of volumes is decoupling data from the container. You can remove an old container, launch a new container from a different image, and attach the same volume.

```mermaid
flowchart LR
    A[Image v1] --> B[Container v1]
    V[(Named volume orders-data)] --> B
    B -->|Remove container| C[Container v1 removed]
    V --> D[Volume still persists]
    E[Image v2] --> F[Container v2]
    D --> F
```

Application update example:

```bash
docker stop orders-api
docker rm orders-api

docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  my-orders-api:1.1
```

The new container uses image `1.1` while continuing to see data inside `orders-data`. Schema or data format upgrades still require compatible migration procedures for the new application version. Volume persistence does not guarantee data compatibility across arbitrary versions.

### Sharing a volume among multiple containers

A single named volume can be mounted into multiple containers. This is helpful when one container produces data and another reads or processes it. However, multiple processes writing concurrently to the same directory can cause conflicts, file corruption, or violate application assumptions.

For databases, never allow multiple database instances to open the same data directory unless the database engine explicitly supports that setup. Sharing a volume does not replace replication, locking, or application-level synchronization.

## 8. Access permissions and security for volume data

Container processes may run under a different UID/GID than host users. If the container user lacks read or write permissions on the volume, the application may report `Permission denied` at startup or when saving data.

Example Dockerfile creating an unprivileged user and data directory:

```dockerfile
FROM alpine:3.20

RUN addgroup -S app \
    && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown -R app:app /var/lib/app

VOLUME ["/var/lib/app"]
USER app
CMD ["sh", "-c", "while true; do sleep 3600; done"]
```

If an empty volume is initialized from a mount point with appropriate ownership, initial data may be copied with matching permissions. For pre-existing volumes or host bind mounts, current permissions may differ. Inspect them:

```bash
docker exec app id
docker exec app ls -ldn /var/lib/app
docker inspect app --format '{{json .Mounts}}'
```

Do not solve permission errors by defaulting to running containers as root or running `chmod -R 777`. Identify the required UID/GID, adjust permissions on the right directory, and grant least privilege. On SELinux-enabled hosts, appropriate security labels may be needed for bind mounts per host policy.

### Protecting sensitive data

Volumes may contain uploaded files, user records, databases, or secrets. Restrict host access permissions, container mount rights, and backup access. Never store real sensitive data in shared lab volumes; use synthetic data for learning.

A container with write access to a volume can alter or delete data inside it. Mount read-only whenever possible, isolate volumes per application, and avoid mounting sensitive host directories unnecessarily.

## 9. Volume backup and restore

Volumes decouple data from containers, yet they do not automatically back up data. If a volume is deleted, storage fails, or an application writes corrupted data, contents can be lost. Define RPO/RTO, backup schedules, retention periods, and restore testing procedures.

### Backing up volume files with a helper container

For simple file data, mount the volume read-only into a helper container and write a tar archive to a host backup directory:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=orders-data,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/orders-data.tar.gz .
```

This command illustrates archiving volume contents into a gzipped tar file. Ensure the application is not mutating data during backup if a consistent copy is required. For live databases, prefer the database engine's native backup/dump tools or consistent snapshots supported by the storage backend.

### Restoring into a new volume

```bash
docker volume create orders-data-restored

docker run --rm \
  --mount type=volume,src=orders-data-restored,dst=/target \
  --mount type=bind,src="$(pwd)/backups",dst=/backup,readonly \
  alpine:3.20 \
  tar -C /target -xzf /backup/orders-data.tar.gz
```

After restoring, attach `orders-data-restored` to the application container and verify ownership, access permissions, and data integrity. For databases, restore using the procedure matching the backup format created.

### Backup is not container export

`docker export` exports a container's filesystem without including contents of mounted volumes in the archive. `docker commit` is also not a volume backup tool. If data lives in a volume, back up the volume separately or use application-level tools. Similarly, `docker save` only saves images, not runtime data in volumes.

## 10. Inspecting volumes and troubleshooting

Common commands:

```bash
# List volumes
docker volume ls

# Inspect details of a volume
docker volume inspect orders-data

# Check which volumes a container mounts
docker inspect orders-api --format '{{json .Mounts}}'

# Check filesystem usage from inside the container
docker exec orders-api df -h /var/lib/orders
```

`docker volume inspect` displays the driver, mountpoint, or driver details depending on the platform. Never edit files directly inside Docker's internal volume store directories while Docker manages the volume; use helper containers or volume driver tools to access data.

### Common scenarios

| Symptom | Possible cause | Verification and fix |
| --- | --- | --- |
| Data disappears after creating a new container | Previous data was in the writable layer or a new anonymous volume was created | Inspect `.Mounts`; switch to a named volume and reattach the same name |
| Application sees an empty directory | Empty mount obscures image content or bind mount source is empty | Check source, mount destination, and copy-up |
| Cannot write data | Mismatched UID/GID, mode, or SELinux label | Check `id`, ownership, modes, and security labels |
| Many unnamed volumes accumulate | Image declares `VOLUME` and containers auto-create anonymous volumes | Use `docker inspect`, assign explicit named volumes, and prune unused volumes after verifying |
| New volume contains default files from the image | Docker copied up content at the mount point | Inspect initial data; use `volume-nocopy` if copying is truly undesired |
| `docker export` lacks application data | Data is stored inside a volume | Back up the volume separately or use application-native backups |
| Compose deletes data | Used `docker compose down -v` or volume deletion | Restore from backup; adjust cleanup procedures |

### Safely cleaning up volumes

Before deleting a volume, confirm no container uses it and whether the data must be kept:

```bash
docker ps -a
docker volume inspect orders-data
docker volume ls
```

Docker blocks deleting a volume currently used by a container. Only remove it after confirming the data is no longer needed and backed up if required:

```bash
docker volume rm orders-data
```

`docker volume prune` can delete many unused volumes at once. Do not run global prune commands on machines holding data from other projects without reviewing the volume list and retention policy.

## 11. Combined example: image with VOLUME deployed with a named volume

Suppose an application writes order records into `/var/lib/orders`. Dockerfile:

```dockerfile
FROM alpine:3.20

RUN addgroup -S app \
    && adduser -S -G app -u 10001 app \
    && mkdir -p /var/lib/orders \
    && chown -R app:app /var/lib/orders

WORKDIR /app
COPY --chown=app:app write-order.sh /app/write-order.sh
RUN chmod +x /app/write-order.sh

VOLUME ["/var/lib/orders"]
USER app
ENTRYPOINT ["/app/write-order.sh"]
```

Script `write-order.sh`:

```sh
#!/bin/sh
set -eu

printf '%s\n' "order created at $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  >> /var/lib/orders/orders.log

cat /var/lib/orders/orders.log
```

Build the image and create a named volume:

```bash
docker build -t order-writer:1.0 .
docker volume create orders-data
```

Run container with the volume:

```bash
docker run --name order-writer-1 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  order-writer:1.0
```

Remove the container and launch a new container using the same volume:

```bash
docker rm order-writer-1

docker run --name order-writer-2 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  order-writer:1.0
```

The second run reads the lines written during the previous run and appends a new line. Data persists because it is stored in the named volume `orders-data`, not inside the container's writable layer.

## 12. Common misconceptions

**"`VOLUME` stores data directly inside the image."** `VOLUME` only marks a mount point in image metadata. Runtime data resides in the volume or mount attached by the engine when creating the container.

**"Declaring `VOLUME` automatically picks a host directory."** A Dockerfile specifies neither a host path nor a volume name. Operators choose a named volume or bind mount at runtime; if omitted, Docker may create an anonymous volume.

**"Removing a container always deletes its volume."** Volumes have their own lifecycle. Anonymous volumes often remain when removing a container with standard `docker rm`; understand cleanup flags and verify before deleting.

**"New volumes are always empty."** If the mount point in the image contains data, Docker can copy that content up into an empty volume by default. Use `volume-nocopy` when needing to disable this behavior.

**"Mounting a volume does not affect files in the image."** A mount hides underlying content beneath the mount point while active. If the mount source is empty, the application may no longer see default image files.

**"A volume is a backup."** A volume is merely storage decoupled from the container. It can still be deleted, corrupted, or miswritten by the application; separate backups and restore testing are required.

**"`docker export` or `docker save` backs up volume data."** `export` omits volume contents; `save` only archives images. Volumes must be backed up using appropriate tools.

## Conclusion

The `VOLUME` instruction marks a mount point in an image and influences how Docker provisions storage when a container runs. When no mount is specified, Docker may create an anonymous volume; when a named volume or bind mount is specified, storage attaches per runtime configuration. Volumes separate data from the writable layer, letting data persist across container replacements, though they do not create automatic backups or manage access permissions for the operator.

When designing images, declare `VOLUME` for data paths that must be decoupled from containers, prepare default seed content before this instruction if copy-up is desired, and avoid relying on build steps after `VOLUME` to modify data there. At deployment time, prefer named volumes for persistent data, use bind mounts when sharing host paths is needed, verify UID/GID permissions, and clearly define volume deletion behavior. A dedicated backup/restore procedure safeguards data across container upgrades and replacements.
