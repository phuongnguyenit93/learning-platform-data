# Separating Persistent Data from the Application Installation Directory

In the chapter **Preparing Applications to Run Properly in Containers**, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. An application typically has both program files and runtime-generated data. These two groups of files have different lifecycles and must reside in different locations on the filesystem.

The application installation directory usually contains binaries, libraries, templates, and static files packaged into the image. Persistent data such as databases, user-uploaded files, business state, or indexes must survive across multiple container replacements. Storing such data directly inside the installation directory or the writable layer risks data loss when containers are replaced, while making images and deployment workflows unpredictable.

The design principle is to **package the program into the image, place state that must persist at a separate data path, and attach that path to an appropriate volume or storage when running the container**. Configuration, logs, and temporary data must also be categorized by their own lifecycles.

## 1. Distinguishing Program Files, Configuration, and Stateful Data

A container should maintain clear boundaries between content types:

- **Application files:** executables, JARs, libraries, static assets, and files required to run the application. They belong to the image and are updated by building a new image.
- **Configuration:** environment-specific parameters such as endpoints, feature flags, log levels, or database names. They are supplied at run time via environment variables, read-only mounted config files, or secret managers.
- **Persistent state:** data that must survive container restarts, recreations, or upgrades, such as databases, uploaded files, user content, processing state, and business data.
- **Logs:** operational events and errors. In containers, applications usually write logs to stdout/stderr for runtime collection; if log files are needed, specify the storage location and rotation policy clearly.
- **Temporary data/cache:** temporary files, regenerable caches, sockets, and PID files. These can typically reside in `/tmp`, `/run`, or a short-lived cache directory.

| Category | Example | Desired Lifecycle | Common Provisioning Method |
| --- | --- | --- | --- |
| Program | `/opt/orders-api/app.jar` | Tied to image version | Build and release image |
| Configuration | `/etc/orders-api/application.yml` | Tied to deployment environment | Environment variables or read-only bind mount |
| Business data | `/var/lib/orders-api` | Across multiple containers | Named volume or external storage |
| User files | `/var/lib/orders-api/uploads` | Across upgrades and restarts | Named volume or object storage |
| Logs | stdout/stderr | Per logging policy | Container logging driver or log platform |
| Temporary files | `/tmp` | Can be lost when container stops | Writable layer or tmpfs |
| Cache | `/var/cache/orders-api` | Can be regenerated | Cache volume or temporary storage as needed |

Not every application needs all of the categories above. The important step is identifying which data must be preserved, which can be regenerated, and which component is responsible for storing it.

## 2. Why Shouldn't Persistent Data Be Stored in the Installation Directory?

Suppose the application is installed at `/app` and stores user files at `/app/uploads`. When the image is built, `/app` belongs to the image filesystem. When the container runs, unmounted changes typically go into the container's writable layer.

If the container is deleted and recreated from the image, the old writable layer is deleted along with the container. Uploaded files can be lost. Even if the old container is kept, replacing it with a container from a new image can cause the application to see a different set of files than the data it generated previously.

```mermaid
flowchart TD
    A[Image v1 contains /app] --> B[Container v1]
    B --> C[Uploaded files written in /app/uploads]
    C --> D[Writable layer of container v1]
    D --> E[Remove container v1]
    E --> F[Writable layer is discarded]
    A --> G[Container v2 from new image]
    G --> H[Old uploaded files are missing]
```

Place persistent data at a separate path, such as `/var/lib/orders-api`, and mount a named volume at that path. When the container is replaced, the volume is reattached and the data persists.

```mermaid
flowchart TD
    A[Image v1 or v2] --> B[New container]
    V[(Named volume orders-data)] --> B
    B --> C[Application reads/writes /var/lib/orders-api]
    D[Replace container] --> E[New container]
    V --> E
```

Separating the data path from the installation directory also makes the image more reproducible: the same image can run in development, testing, and production environments with separate volumes or storage without modifying image contents.

## 3. Choosing Paths for Each File Type

Linux provides helpful filesystem conventions when organizing an application. Containers are not required to adhere to the entire structure of a traditional Linux server, but using meaningful paths makes things easier for operators to understand and manage.

| Path | Common Purpose | Example in Containerized App |
| --- | --- | --- |
| `/opt/<app>` | Installation bundle or self-managed app | `/opt/orders-api/app.jar` |
| `/usr/local/bin` | Locally installed executables | `/usr/local/bin/orders-cli` |
| `/etc/<app>` | System or application configuration | `/etc/orders-api/application.yml` |
| `/var/lib/<app>` | Persistent stateful data | `/var/lib/orders-api/uploads`, metadata |
| `/var/log/<app>` | File-based logs if truly needed | `/var/log/orders-api/` |
| `/var/cache/<app>` | Regenerable cache | `/var/cache/orders-api/` |
| `/run/<app>` | Short-lived runtime state like PID/sockets | `/run/orders-api/` |
| `/tmp` | Temporary files | Intermediate upload files, scratch files |

For simply packaged applications, `/app` is also a common installation directory. If using `/app`, place persistent data at a different path such as `/var/lib/app` or `/data`.

### Persistent Data vs. Regenerable Data

Not every file created at run time requires a volume. Classify according to data loss impact:

- Databases, uploaded files, and user data: require durable storage, backups, and a restore plan.
- HTTP caches, template caches, or downloadable files that can be recreated: can use a temporary cache directory or a volume depending on regeneration cost.
- Intermediate files for a single request: usually placed in `/tmp` and deleted after processing.
- PID files, Unix sockets, and lock files: belong to runtime state, typically placed in `/run` or an appropriate temp directory, and do not need to persist across restarts.
- Logs: prefer stdout/stderr; if writing to files, log rotation and size limits are required.

Do not put all of `/var` or `/app` on a volume just to persist one subdirectory. Overly broad mounts can obscure application files, configurations, or default files inside the image.

## 4. Attaching Persistent Data with Named Volumes

Named volumes are a suitable choice when Docker needs to manage data independently of containers. Create a volume:

```bash
docker volume create orders-data
```

Run the application and mount the volume at the data path:

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

The application reads and writes data at `/var/lib/orders-api`. On the host, data is managed by the Docker volume driver; do not rely on a specific internal Docker Engine host path for direct access. Use the Docker CLI or helper containers to inspect, back up, and restore volumes.

If the container is removed, the named volume continues to exist until explicitly removed. Creating a new container and mounting the same volume allows the application to continue using the existing data:

```bash
docker rm -f orders-api

docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.1
```

Keeping the volume does not guarantee that the data schema or format is compatible with the new image. Before upgrading, prepare data migrations, backups, and a rollback plan.

### Anonymous Volumes vs. Named Volumes

If a Dockerfile declares `VOLUME` but the run command does not specify an explicit mount, Docker may create an anonymous volume. This volume has an auto-generated name, making it harder to identify and reuse. For production data, explicitly declare named volumes in `docker run`, Compose, or the orchestration platform.

```dockerfile
VOLUME ["/var/lib/orders-api"]
```

The `VOLUME` instruction marks a mount point in the image. It does not name the volume, choose a host directory, or automatically create backups. Runtime configuration must still specify the volume to use.

## 5. Using Bind Mounts When Data Needs to Reside at a Host Path

A bind mount attaches a specific path on the host into the container. This is useful in local development, when files need to be shared, or when data is managed by a system outside Docker.

```bash
mkdir -p ./local-data

docker run -d \
  --name orders-api-dev \
  --mount type=bind,src="$(pwd)/local-data",dst=/var/lib/orders-api \
  orders-api:1.0
```

The `local-data` directory on the host becomes the persistent data store. If the container is removed, files remain in that directory. However, bind mounts depend on host paths, file permissions, and file-sharing settings of Docker Desktop or the runtime environment.

For production environments, named volumes are usually easier to manage with Docker Engine. If multi-host shared storage, centralized backups, or scalable capacity is needed, evaluate appropriate storage backends or storage services rather than bind-mounting to a single host's local directory.

### Avoid Accidentally Mounting Over the Installation Directory

When mounting a host directory onto `/app`, the mount contents hide the existing `/app` contents inside the image. If the host directory is empty, the application may no longer see the JAR, binary, or static files packaged in the image.

Mount directly onto the data directory such as `/var/lib/orders-api`, not onto the directory containing the program. If configuration files are needed, mount them separately onto `/etc/orders-api` in read-only mode.

## 6. Separating Configuration from Data and Images

Environment-specific configuration should not be hardcoded into the image if the same image must run across multiple environments. Configuration can be passed via environment variables:

```bash
docker run -d \
  --name orders-api \
  -e APP_DATA_DIR=/var/lib/orders-api \
  -e DATABASE_URL=jdbc:postgresql://db:5432/orders \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

For configuration files, use a read-only bind mount:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,src="$(pwd)/config/application.yml",dst=/etc/orders-api/application.yml,readonly \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Passwords, tokens, and private keys should not be placed in the image, Dockerfile, build arguments, or committed configuration files. Supply secrets using platform secret mechanisms, secret managers, or appropriately restricted mounts. Configuration and data also have different lifecycles: configuration can change per environment, whereas data must persist across deployments.

## 7. Dockerfile Example Separating Application and Data

Example of a Java application writing state files to `/var/lib/orders-api`:

```dockerfile
FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app app \
    && install -d -o app -g app /opt/orders-api /var/lib/orders-api

WORKDIR /opt/orders-api
COPY --chown=app:app target/orders-api.jar /opt/orders-api/app.jar

ENV APP_DATA_DIR=/var/lib/orders-api
VOLUME ["/var/lib/orders-api"]

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/orders-api/app.jar"]
```

In the Dockerfile:

- `/opt/orders-api` holds the JAR and is updated via new images.
- `/var/lib/orders-api` is where the application writes persistent data.
- `APP_DATA_DIR` tells the application the data directory path.
- `VOLUME` marks the mount point, while the runtime attaches a specific named volume.
- User `10001` runs the application to reduce privileges inside the container.

The data directory is created and granted permissions before the `VOLUME` instruction. When a new volume is attached to a mount point containing content, Docker can copy-up initial content from the image into the volume. With a named volume that already contains data, the volume's contents are preserved and hide the underlying image contents.

### Running with a Named Volume

```bash
docker volume create orders-data

docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

If the application reports write permission errors, check the process UID/GID and the volume's permissions. Do not default to running as root or granting `777`; fix ownership/mode properly on the data directory according to system policy.

## 8. Declaring Persistent Data in Docker Compose

Compose helps declare services and named volumes in the same file:

```yaml
services:
  api:
    image: orders-api:1.0
    environment:
      APP_DATA_DIR: /var/lib/orders-api
      DATABASE_URL: jdbc:postgresql://db:5432/orders
    volumes:
      - orders-data:/var/lib/orders-api
      - type: bind
        source: ./config
        target: /etc/orders-api
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"
    read_only: true
    tmpfs:
      - /tmp
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  orders-data:
  db-data:
```

The example illustrates two types of persistent state:

- `orders-data` stores files or state managed by the API application.
- `db-data` stores the database in the PostgreSQL image's default data directory.
- `./config` is a read-only bind mount providing configuration.
- `tmpfs` provides an in-memory temporary area for `/tmp` when the root filesystem is read-only.
- `read_only: true` makes the API service's root filesystem read-only; the application can write only to explicitly provisioned mounts or temporary regions.

The password in the example is an illustrative value for a lab environment only. Production must use platform secrets or a secret manager. In Compose, the API service connects to the database via hostname `db` and internal port 5432; there is no need to publish the database port to the host unless access from outside the Compose network is required.

Launch:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 api db
```

When upgrading the API image, preserve the named volumes `orders-data` and `db-data`. `docker compose down` stops and removes the project's containers/networks while keeping named volumes by default. `docker compose down -v` also removes project-managed volumes and can cause data loss; use it only when intentionally resetting a lab.

## 9. Running Applications with a Read-Only Root Filesystem

Separating data from the installation directory enables turning on a read-only root filesystem. This configuration prevents processes from arbitrarily writing files into the image filesystem and clarifies where data is allowed to reside.

Example:

```bash
docker run -d \
  --name orders-api \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

In this configuration:

- The container's root filesystem is read-only.
- `/tmp` is a size-limited tmpfs, not persistent data.
- `/var/lib/orders-api` is a writable volume for data that must persist.
- Other paths are writable only if separately mounted or granted a writable region.

Before enabling read-only, identify every path the application writes to, including caches, temporary upload folders, PID files, sockets, and library directories. Redirect them to the right storage type. Do not turn caches or temporary files into persistent data unnecessarily.

## 10. Data Ownership and UID/GID

Volumes are accessed by processes inside the container, while data is stored by the engine backend or on the host. If the application runs with a UID/GID lacking permissions on the mount directory, write operations will fail.

Inspect process identity and directory permissions:

```bash
docker exec orders-api id
docker exec orders-api ls -ldn /var/lib/orders-api
docker inspect orders-api --format '{{json .Mounts}}'
```

With a new named volume, Docker can copy-up data from the mount point in the image, including initial ownership. With an existing volume or host bind mount, existing permissions affect write capability. A controlled initialization step can be used to set owner/mode, while avoiding overly broad permissions or corrupting old data.

On Linux, container UID/GID are typically mapped directly or via user namespaces depending on configuration. Rootless Docker and user namespace remapping can make the mapping differ from values seen inside the container. With bind mounts on Docker Desktop, permissions are translated through the platform's file-sharing layer. Verify on the actual target runtime environment rather than assuming identical permissions across all hosts.

## 11. Migrating Existing Data Out of the Installation Directory

If an older application stored data at `/app/uploads`, adding a new mount at that path can obscure existing data. Before switching over, copy old data into a new volume or storage location.

General procedure:

1. Identify the exact legacy data directory and the amount of data to migrate.
2. Stop new writes or put the application into maintenance mode to obtain a consistent copy.
3. Back up the old data before changing configurations.
4. Create the target named volume or storage.
5. Copy data to the new location while preserving appropriate ownership/mode.
6. Update application configuration to use the new path, e.g. `/var/lib/orders-api/uploads`.
7. Attach the volume to the new container and verify file counts, checksums, or business queries.
8. Delete old data only after verification and confirming a recoverable backup exists.

### Example Migrating a Directory Using a Helper Container

Suppose the legacy container has data at `/app/uploads`. You can copy data out to the host:

```bash
mkdir -p ./migration/uploads
docker cp old-orders-api:/app/uploads/. ./migration/uploads/
```

Create a new volume:

```bash
docker volume create orders-uploads
```

Copy data into the volume:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/migration/uploads",dst=/source,readonly \
  --mount type=volume,src=orders-uploads,dst=/target \
  alpine:3.20 \
  sh -c 'cp -a /source/. /target/'
```

After copying, adjust the volume's ownership to match the UID/GID used by the new application if necessary. Mount the volume at the new path in the container:

```bash
docker run -d \
  --name orders-api-v2 \
  --mount type=volume,src=orders-uploads,dst=/var/lib/orders-api/uploads \
  orders-api:2.0
```

Verify that the application reads the old data and can write new data. For databases or continuously changing data, use native backup/dump or consistent snapshots instead of raw file copying while the application is actively writing.

## 12. Backup, Restore, and Data Lifecycle

Volumes allow data to survive independently of containers, but they do not replace backups. Volumes can still be deleted, storage can fail, or applications can write bad data. Define:

- Which data requires backups and backup frequency.
- Recovery time objective (RTO) and acceptable recovery point objective (RPO).
- Backup retention period and storage location separate from the original host/container.
- How to verify integrity and perform periodic restore drills.
- Schema migration and rollback procedures during application upgrades.

For regular files, a helper container can be used to archive a volume. Example:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=orders-uploads,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/orders-uploads.tar.gz .
```

For databases, prefer native backup tools such as `pg_dump`, `pg_basebackup`, or supported snapshot mechanisms. Copying database data files while the server is writing can produce an inconsistent copy unless a database-supported method is used.

Restores should be tested into a new volume before replacing production data. After restoring, verify permissions, data version, schema, and the application's ability to read and write.

## 13. Common Errors When Separating Data

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Uploaded files disappear after container recreation | Data was written into the writable layer | Switch to a named volume or durable storage |
| App cannot find JAR after adding volume | Volume mounted onto `/app`, hiding application files | Move the mount to `/var/lib/<app>` |
| App reports `Permission denied` | Process UID/GID lacks permission on the volume | Check owner/mode and grant minimal permissions |
| New volume contains old default data | Docker copied up content from the mount point | Inspect initial contents or use `volume-nocopy` when appropriate |
| Image updated but data remains unchanged | Volume retains state from the previous version | Run controlled data migrations |
| `docker compose down -v` caused data loss | Command removed project named volumes | Restore from backup; revise cleanup procedures |
| Logs fill up the writable layer | App writes logs to files in container filesystem | Log to stdout/stderr or configure log rotation and separate storage |
| Cache grows large and persists long-term | Cache placed alongside persistent state | Separate cache, set limits, and allow regeneration |

When investigating, start by inspecting actual mounts:

```bash
docker inspect orders-api --format '{{json .Mounts}}'
docker exec orders-api df -h
docker exec orders-api mount
```

Cross-check the path the application writes to against mount destinations. If the path does not lie on a volume or bind mount, the data may be going into the writable layer.

## 14. Filesystem Design Checklist for Containerized Applications

| Question | What to Confirm |
| --- | --- |
| Where is the program installed? | Stable path inside image such as `/opt/<app>` or `/app` |
| Where is business data stored? | Separate path such as `/var/lib/<app>` or `/data` |
| How is configuration supplied? | Environment variables, read-only config mounts, or secret manager |
| Where are logs written? | Prefer stdout/stderr; if file-based, rotation and limits are required |
| Where are temporary files stored? | `/tmp`, `/run`, or appropriate tmpfs |
| Do mounts obscure application files? | Never mount persistent volumes over the installation directory |
| Which storage type is used? | Named volume, bind mount, tmpfs, or external storage matching lifecycle |
| Are access permissions correct? | Appropriate UID/GID, owner, mode, and security labels |
| Are backups and restores in place? | Verified backups, testing, and recovery procedures |
| How is data upgraded? | Migrations, compatibility testing, and rollback plan |
| Can read-only root filesystem be enabled? | All writable paths identified and mounted separately |

## Common Misconceptions

**"When a container is deleted, the volume is also deleted."** Volumes have their own lifecycle. Removing a regular container does not automatically remove a named volume; volumes are only lost when explicitly deleted or removed by cleanup commands that include volume-deletion flags.

**"Placing data in the application directory is safe because the image still exists."** An image holds the file versions from build time. Runtime changes in the writable layer do not update the image and can be lost when the container is replaced.

**"Just declaring `VOLUME` means the data is backed up."** `VOLUME` only marks a mount point. It does not create backups, name the volume, or dictate where it is stored on the host.

**"Mounting a volume onto `/app` is the simplest way to keep all files."** Mounting can hide binaries and files packaged in the image. Mount only onto paths designated for data that needs to persist.

**"Every file generated at run time needs to be saved permanently."** Caches, temporary files, PIDs, and sockets can usually be regenerated. Only data required to survive the container lifecycle needs persistent storage.

**"Sharing a volume among multiple containers is always safe."** Multiple writers can conflict or corrupt data. Synchronization, locking, or storage/applications supporting concurrent access are required.

**"A read-only root filesystem prevents the application from running."** The application can still run if paths needing writes are given appropriately targeted volumes or tmpfs.

## Conclusion

Separating persistent data from the installation directory allows images to be replaced without losing application state. Place programs in `/opt/<app>` or `/app`, configuration in `/etc/<app>`, business data in `/var/lib/<app>`, logs to stdout/stderr, and temporary files in `/tmp` or tmpfs. Attach named volumes or durable storage to the data path when running containers; use bind mounts when sharing a specific host path is required.

This design must be paired with proper UID/GID permissions, backups/restores, data migrations, and safe cleanup procedures. Before modifying a legacy application, copy existing data to separate storage, verify the data, and update path configurations. When programs, configuration, and state have independent lifecycles, images become reproducible, containers become replaceable, and data is preserved across deployments.
