# Declaring Volumes, Bind Mounts, and Preserving Data on `down`

In the **Running Multi-Container Applications with Docker Compose** chapter, this lesson explains how to store persistent data for Compose applications using named volumes and bind mounts, while clarifying what happens to data when running `up`, `stop`, `rm`, and `down`. Choosing the right mount type and understanding volume lifecycles allow operators to update applications, recreate containers, or stop an entire project without accidentally deleting data that needs to be kept.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. For multi-container applications, Compose describes how services share or own data; understanding volumes and bind mounts is essential for repeatable deployments and recovery after incidents.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish a container's writable layer, anonymous volumes, named volumes, and bind mounts.
- Declare volumes at both service level and top level in a Compose file.
- Choose named volumes for application data that must persist across container lifecycles.
- Choose bind mounts for config files, source code, or data managed directly on the host.
- Understand how Compose names volumes by project and how to use external volumes.
- Predict whether data persists or is lost after `compose stop`, `rm`, `down`, `down -v`, and `up`.
- Avoid deleting volumes containing critical data.
- Inspect mounts, volume metadata, and data after recreating containers.
- Establish backup, restore, and recovery-testing procedures.

## 1. Why Must Data Live Outside the Container Lifecycle?

A container is created from an image and has its own writable layer. When the container is removed, its writable layer is also deleted. Consequently, application data written directly to the container filesystem can be lost when the container is recreated or removed.

For example, if a database writes files to `/var/lib/postgresql/data` with no volume mounted at that path, the data sits in the writable layer. When `docker compose down` runs, the database container is deleted and the data in that layer is lost.

Volumes decouple data from the container lifecycle:

~~~text
Compose project
    |
    +-- service: db
    |      |
    |      +-- container filesystem
    |      |
    |      +-- /var/lib/postgresql/data
    |                  |
    |                  +---- named volume: project_pgdata
    |
    +-- service: api
           |
           +-- container filesystem
~~~

When the database container is recreated, Docker reattaches the named volume to the same mount target. Data continues to exist even though the old container was deleted.

Distinguish three lifecycles:

- **Container:** lifecycle of the process and writable layer.
- **Volume:** storage lifecycle managed by Docker or externally.
- **Compose project:** group of services, networks, and resources created and managed by Compose under a project name.

Stopping or removing a container does not equate to deleting a volume. Conversely, a command with a volume-removal flag can delete data even when containers are already stopped.

## 2. Common Storage Types

Docker provides several ways to supply data to a container. They differ in storage location, management, and lifecycle.

| Type | Data Source | Typical Lifecycle | Best Suited For |
|---|---|---|---|
| Writable layer | Container's writable layer | Tied to container; lost when container is deleted | Temporary files, regenerable caches |
| Anonymous volume | Auto-created by Docker without a user-chosen stable name | Survives container removal unless explicitly deleted; hard to reuse intentionally | Cases where an image declares `VOLUME` or quick tests |
| Named volume | User-declared volume with a name | Independent of containers; reattachable to new containers | Databases, uploads, persistent application data |
| Bind mount | Specific file or directory on the host | Tied to the host path | Source code, configuration, files managed outside Docker |
| tmpfs mount | In-memory storage on host/kernel | Lost when mount/container stops | Ephemeral data that should not touch disk |

No mount type is a substitute for backups. Named volumes let data survive container recreation, but they do not protect against accidental deletion, disk failure, host failure, or volume removal commands. Bind mounts likewise depend on the durability and backups of the host filesystem.

## 3. What Is a Named Volume?

A named volume is a storage area managed by Docker and referenced by name. Compose can create the volume on first service launch and attach it to the container at the mount target.

Example declaration in Compose:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

In this example:

- `pgdata` at the service level is the source volume.
- `/var/lib/postgresql/data` is the path inside the container.
- `pgdata` at the top level declares the Compose-managed volume.
- Compose creates the volume if it does not exist and attaches it to service `db`.

Docker typically prefixes the actual name with the project name, such as `myproject_pgdata`. Project names prevent collisions when multiple Compose projects declare a volume named `pgdata`.

Inspect volumes:

~~~bash
docker volume ls
docker volume inspect myproject_pgdata
~~~

The actual name may vary depending on the project name. You can inspect the container to verify which volume is attached:

~~~bash
docker inspect db-container
~~~

Or view only the mounts section:

~~~bash
docker inspect --format '{{json .Mounts}}' db-container
~~~

Named volumes are appropriate for database files, queues, uploaded files, or application data that must survive container replacement.

## 4. What Is a Bind Mount?

A bind mount maps a specific file or directory on the host into a path inside the container. Docker does not create an independent named storage area; it uses the source path specified by the operator directly.

Example:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
~~~

Where:

- `./site` is a directory on the host, resolved relative to the Compose project/file location.
- `/usr/share/nginx/html` is the mount target inside the container.
- `:ro` sets the mount to read-only mode.
- `./nginx.conf` is a configuration file on the host.

Bind mounts are suitable when operators need to view, edit, or manage files directly on the host. Common examples include mounting source code in development, Nginx configs, externally managed certificates, or data directories populated by another system.

### Declaring Bind Mounts with Long Syntax

Compose supports long syntax to specify source, target, and options explicitly:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

`create_host_path: false` requires the source path to already exist, preventing Docker from automatically creating an empty directory on the host due to a typo. Support depends on the Compose version; use a modern version and validate configuration before deployment.

With short syntax, Compose may create a host directory if the bind source path does not exist. This behavior is convenient for quick experiments but can mask typos or mount the wrong directory. For critical data, long syntax and pre-flight path checks reduce risk.

## 5. Comparing Named Volumes and Bind Mounts

| Criterion | Named Volume | Bind Mount |
|---|---|---|
| Source | Docker-managed storage area | File/directory path on the host |
| Declaration | Volume name | Host path |
| Data location | Managed by Docker volume driver | Specified location on the host |
| Portability | Relatively independent of project directory layout | Depends on host paths and filesystem |
| File management | Primarily via volume APIs and containers/helpers | Managed directly from the host |
| Best suited for | Databases, application data | Source code, configs, host-managed files |
| Common risks | Accidental volume deletion, missing backups | Wrong path, host permissions, OS differences |
| Performance | Usually well suited for container data; varies by driver/platform | Depends on filesystem sharing and platform |

No single choice fits every dataset. For stateful database storage, named volumes are usually the best default. For configuration files edited and managed on the host, bind mounts fit better. Avoid bind-mounting a broad host directory into a container when the application only needs a few files.

## 6. Declaring Multiple Volumes in One Compose Project

A service can use multiple mounts at once. Example of an application with database data, uploaded files, and static configuration:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

  api:
    image: orders-api:2.4.1
    volumes:
      - upload-data:/app/uploads
      - type: bind
        source: ./config
        target: /app/config
        read_only: true

volumes:
  db-data:
  upload-data:
~~~

In this example:

- `db-data` stores database data.
- `upload-data` stores user-uploaded files.
- `./config` is mounted read-only for the application to read settings.
- Two named volumes are declared at the top level and can be created automatically by Compose.

If multiple services need access to the same named volume, they can declare the same source. However, you must evaluate permissions, concurrent writes, and how the application handles files. Not every filesystem or database is safe when multiple containers write to the same data directory simultaneously.

## 7. Volume Names and Compose Project Names

Compose typically prepends the project name to resource names to isolate projects. If a project is named `shop`, a declared volume `pgdata` usually gets the actual name `shop_pgdata`.

The project name can be set via:

- The `-p` flag when running Compose.
- The `COMPOSE_PROJECT_NAME` environment variable.
- The project-level `name` attribute in the Compose file.
- The project directory name by default rules.

Example:

~~~bash
docker compose -p shop up -d
docker volume ls
~~~

With the same Compose file but a different project name, Compose creates separate volumes. This is useful when running multiple lab environments or multiple copies of an application, yet it can also trick an operator into thinking old data disappeared when a new container is actually attached to a different project's volume.

### Using a Fixed Volume Name

You can assign a specific physical name:

~~~yaml
volumes:
  pgdata:
    name: shared-postgres-data
~~~

Compose then uses the literal name `shared-postgres-data` without adding a project prefix. This is helpful when a volume must be referenced across projects, though you must prevent two projects from inadvertently writing simultaneously to an area not designed for concurrent access.

### Using an External Volume

If the volume is already created and managed outside Compose:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
    external: true
    name: shared-postgres-data
~~~

Create the volume beforehand:

~~~bash
docker volume create shared-postgres-data
~~~

With `external: true`, Compose requires the volume to exist. Compose neither creates this volume nor deletes it when running `docker compose down -v`. Lifecycle management belongs to the operator or an external system.

## 8. Anonymous Volumes and Volumes Declared in Images

An anonymous volume has no user-assigned stable name. It can appear when a Dockerfile uses the `VOLUME` instruction or when a mount specifies only a target without a source.

Dockerfile example:

~~~dockerfile
FROM example/app:1.0
VOLUME /app/data
~~~

When creating a container, Docker may create an anonymous volume for `/app/data`. Data inside it is separated from the writable layer, though it is harder for operators to identify and intentionally reuse than a named volume.

Anonymous volumes can survive container removal unless explicitly deleted. However, do not rely on auto-generated names to manage critical data. When containers are recreated after a `down` and `up` cycle, Compose does not guarantee reattaching the old anonymous volume the way an explicitly referenced named volume does.

If data must be kept, declare a named volume in Compose for stable naming and transparent lifecycle management.

## 9. How Does Data Survive Across Compose Commands?

This is the most critical section when operating a project.

| Command | Containers | Named Volumes | Anonymous Volumes | Bind Mount Sources |
|---|---|---|---|---|
| `docker compose stop` | Stopped, not removed | Preserved | Preserved | Preserved |
| `docker compose start` | Starts existing containers | Reattached as before | Reattached as before | Reuses host path |
| `docker compose restart` | Restarts containers | Preserved | Preserved | Preserved |
| `docker compose up -d` | Created or updated | Created if missing; reused by name | May create new volumes if container is recreated without named source | Reuses host path |
| `docker compose rm` | Removes stopped containers | Usually preserved | Preserved unless volume removal is requested | Host data preserved |
| `docker compose down` | Removes project containers and networks | Preserved by default | Not automatically removed by default | Host data preserved |
| `docker compose down -v` | Removes containers and networks | Removes Compose-managed named volumes in the project | Removes anonymous volumes attached to containers | Does not delete host bind mount data |

This table reflects typical Docker Compose behavior. External volumes are not deleted by Compose even with `down -v`. Check documentation for your Compose version when using plugins, drivers, or special options.

### Why Does `down` Keep Named Volumes by Default?

`docker compose down` stops and removes containers and networks created by Compose for the project. By default, it does not delete named volumes. Consequently, the next `docker compose up -d` can create new containers and reattach the existing named volumes.

This mechanism allows database data to survive container lifecycles. `down` is not a backup operation; it simply removes container and network resources within project scope.

### Why Is `down -v` Dangerous?

The `-v` flag tells Compose to delete named volumes declared in the Compose file and anonymous volumes attached to containers. If a named volume holds a database or user uploads, data can be permanently lost without backups.

External volumes are retained because Compose does not own their lifecycle. Bind mounts are also untouched by `down -v` because the data resides at host paths outside Docker's volume store.

Do not use `docker compose down -v` as a default cleanup command in environments with data to retain.

## 10. Hands-On: Proving Named Volumes Survive `down`/`up`

Create a lab directory and Compose file:

~~~yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "mkdir -p /data && echo first-run >> /data/history.txt && sleep 3600"]
    volumes:
      - lab-data:/data

volumes:
  lab-data:
~~~

Start the project:

~~~bash
docker compose up -d
docker compose ps
~~~

Read data inside the container:

~~~bash
docker compose exec writer cat /data/history.txt
~~~

Stop and remove project containers and networks:

~~~bash
docker compose down
~~~

Verify the volume still exists:

~~~bash
docker volume ls
docker volume inspect <project-name>_lab-data
~~~

Start again:

~~~bash
docker compose up -d
~~~

Read the file again:

~~~bash
docker compose exec writer cat /data/history.txt
~~~

The `first-run` line is still present because the named volume was reused. You can append another line and repeat the cycle to observe data continuing to persist.

Once the lab is finished and you are sure the data is no longer needed, remove the volume:

~~~bash
docker compose down -v
~~~

Run this step only in a lab project. In projects with important data, verify volumes and back up before deletion.

## 11. Hands-On Bind Mounts and Observing Data on the Host

Create the directory:

~~~bash
mkdir -p ./site
printf 'Hello from host\n' > ./site/index.html
~~~

Compose file:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

Start:

~~~bash
docker compose up -d
~~~

Inspect contents from the host:

~~~bash
cat ./site/index.html
~~~

Check HTTP:

~~~bash
curl http://localhost:8080/
~~~

Edit the file on the host:

~~~bash
printf 'Updated from host\n' > ./site/index.html
~~~

Call HTTP again to observe the change. Bind mounts map the host directory directly, so the container sees the updated contents according to the platform's filesystem mechanism. Then run:

~~~bash
docker compose down
~~~

The `./site/index.html` file remains on the host. Even `down -v` does not delete this file because it is a bind mount rather than a named volume.

## 12. Volume Mounts Can Obscure Existing Image Contents

When mounting a volume or bind mount to a path inside a container, any existing contents at that destination path inside the image are obscured while the mount is active.

For example, if an image contains `/app/config/default.yml` and you mount an empty host directory at `/app/config`, the container will no longer see that default file through the mounted path.

With a new named volume, Docker normally copies existing contents at the target directory from the image into the volume on initial volume creation. You can disable this copy behavior with `volume.nocopy` when appropriate.

Example:

~~~yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - type: volume
        source: app-data
        target: /app/data
        volume:
          nocopy: true

volumes:
  app-data:
~~~

With bind mounts, host data obscures image contents at the target. There is no default copy from the image to the host directory. Consequently, mounting an empty directory by mistake can deprive the application of default config files or assets packaged in the image.

Before mounting, determine what default data exists at the target and whether the volume needs initialization.

## 13. Data Ownership and Permissions

Volumes do not automatically resolve all permission issues. Applications inside containers often run with a specific UID/GID. If the directory inside a volume has a different owner or lacks write permissions, the application may report `permission denied`.

Check the container's user:

~~~bash
docker compose exec db id
~~~

Check mount directory permissions:

~~~bash
docker compose exec db ls -ld /var/lib/postgresql/data
~~~

Inspect mount info on the host:

~~~bash
docker inspect <container-name>
docker volume inspect <volume-name>
~~~

Do not casually run `chmod -R 777` on volumes. Determine the UID/GID used by the image, how the runtime maps user namespaces, and the application's requirements. With bind mounts, host filesystem permissions directly affect access inside the container.

On Linux with SELinux, bind mounts may need appropriate labels. On Docker Desktop, file sharing and filesystem translation can affect permissions and performance. Apply options suited to your actual platform and policy rather than blindly copying settings from another host.

## 14. Database Data Must Be Backed Up Consistently

Named volumes protect data against routine container removal, but they do not guarantee a recoverable database. Copying data files directly while a database is writing can yield an inconsistent copy.

For databases, prefer application- or engine-level backup tools:

~~~bash
mkdir -p backups
docker compose exec -T db pg_dump -U app appdb > backups/appdb.sql
~~~

This command illustrates a PostgreSQL logical dump. Accounts, databases, and authentication settings must match your actual setup. Backup files can also contain sensitive data and require proper access controls, encryption, and retention.

Restore into a prepared database:

~~~bash
cat backups/appdb.sql | docker compose exec -T db psql -U app appdb
~~~

For file-based databases or data lacking a suitable dump utility, stop the service or take a consistent snapshot before copying the volume. Never copy an actively changing data directory and treat it as a reliable backup.

### Backing Up a Volume with a Helper Container

For volumes containing static files or brought to a consistent state, you can use a temporary container to archive data. Example on a Linux shell:

~~~bash
mkdir -p backups
docker run --rm \
  --mount type=volume,source=myproject_lab-data,target=/source,readonly \
  --mount type=bind,source="$PWD/backups",target=/backup \
  alpine:3.20 \
  tar -czf /backup/lab-data.tar.gz -C /source .
~~~

Replace `myproject_lab-data` with the actual volume name and ensure no application is writing to the volume in a way that creates an inconsistent copy. The backup directory on the host must exist and be writable.

Do not modify files directly inside Docker's internal storage directory using a host path found from `mountpoint` unless you understand the driver and volume state. Using the Docker volume API or a helper container keeps operations cleanly routed through mount points.

## 15. Restoring a Volume from Backup

Restores should target a clearly identified destination volume. If old data is still important, do not overwrite it immediately; create a new volume or preserve a backup before replacing it.

Example creating a new volume:

~~~bash
docker volume create restored-lab-data
~~~

Extract the archive into the new volume:

~~~bash
docker run --rm \
  --mount type=volume,source=restored-lab-data,target=/restore \
  --mount type=bind,source="$PWD/backups",target=/backup,readonly \
  alpine:3.20 \
  tar -xzf /backup/lab-data.tar.gz -C /restore
~~~

Then configure the service to use the restored volume. You can declare it as an external volume:

~~~yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "cat /data/history.txt && sleep 3600"]
    volumes:
      - restored-data:/data

volumes:
  restored-data:
    external: true
    name: restored-lab-data
~~~

Start the service and verify the data. For databases, follow the engine's own restore procedures; do not assume volume file archives are suitable for restoring every database management system.

A backup is only valuable if restore is tested. Perform periodic restore drills in an isolated environment and record recovery time, potential data loss, and required steps.

## 16. Compose Commands Related to Data Lifecycle

| Command | Primary Effect | Data Note |
|---|---|---|
| `docker compose up -d` | Create or update services/containers | Named volumes with matching names are reused |
| `docker compose stop` | Stop containers | Deletes neither containers nor volumes |
| `docker compose start` | Start stopped containers | Reuses existing mounts |
| `docker compose restart` | Restart services/containers | Does not delete volumes |
| `docker compose rm` | Remove stopped containers | Exercise caution with `-v` for anonymous volumes |
| `docker compose down` | Remove project containers and networks | Preserves named volumes by default |
| `docker compose down -v` | Also removes Compose-managed named and anonymous volumes | Can delete data |
| `docker volume ls` | List volumes | Used to identify resources |
| `docker volume inspect` | View volume metadata | Does not show backups or guarantee data safety |
| `docker volume rm` | Delete specified volume | Data-destructive operation; verify first |

Before any deletion command, verify the project name and actual volume names:

~~~bash
docker compose ls
docker compose ps
docker volume ls
docker volume inspect <volume-name>
~~~

Do not rely on guessed volume names. Project prefixes, `name` attributes, and external volumes can make the actual name differ from the identifier written in the service.

## 17. Common Pitfalls When Using Volumes with Compose

### Data Disappears After Container Recreation

Check whether the service mounts the named volume to the exact path where the application writes data. If the application writes elsewhere, data stays in the writable layer and is lost when the container is deleted.

### Running `up` Does Not Show Old Data

Compose may be using a different project name and creating a fresh named volume. Inspect `docker compose ls`, `docker volume ls`, the project name, and container mounts. Do not rush to delete the old volume, as the data may still reside there.

### `down` Followed by `up` Creates Empty Data

If using an anonymous volume or a bind mount pointing to a different host directory, the new container may not reuse the old data. Use a named volume with a stable source or verify the bind path explicitly.

### Accidentally Deleting Data with `down -v`

The `-v` flag removes Compose-managed named volumes and anonymous volumes attached to containers within the project. Halt deployment actions, identify affected volumes, and restore from backup if available. Do not continue writing new data to volumes or filesystems that might still be recoverable before assessing the incident.

### Bind Mount Creates an Unexpected Empty Directory

Short syntax can create the source directory when it does not exist. Check working directory, relative paths, and host permissions. Use long syntax with `create_host_path: false` when you want to fail fast if a path is missing.

### Application Reports `permission denied`

Inspect UID/GID, mode, owner, parent directories, and SELinux. Avoid opening permissions with `777`; grant the right permissions to the application's user/group.

### Mount Obscures Existing Files in the Image

Check the source contents of the bind mount or volume. Mounting over a directory that holds files in the image hides those files inside the container. For new named volumes, check initial data-copy behavior and the `nocopy` option.

### Volume Runs Out of Space

Check filesystem or storage backend capacity, database logs, and growing datasets. Prune data according to application policies, expand capacity, or resize the storage backend. Never delete database data files directly to free space without understanding the impact.

## 18. Choosing a Storage Model by Data Type

| Data | Typically Suitable Choice | Reason |
|---|---|---|
| Database files | Named volume or dedicated storage backend | Decoupled from containers with clear lifecycle management |
| User-uploaded files | Named volume or object storage | Survives recreation; object storage fits sharing/scaling needs |
| Development source code | Bind mount | Edit on host and observe changes in container |
| Operator-managed config files | Read-only bind mount or config mechanism | Controlled content from host |
| Temporary files | `tmpfs` or writable layer | Regenerable; no long-term persistence needed |
| Cache | Named volume or cache service | Depends on data value and regeneration cost |
| Multi-host shared data | Network/object storage or data service | Local named volumes do not auto-sync across hosts |

A named volume on one Docker host is not automatically distributed storage. If a workload moves to another host, a local volume may not follow. Use an appropriate volume driver or storage service if data must be shared or migrated across nodes.

## 19. Checklist Before Running `down` or Changing Compose

- [ ] Identify which services store data and their exact mount targets.
- [ ] Identify mount types: writable layer, anonymous volume, named volume, or bind mount.
- [ ] Check project name and actual volume names.
- [ ] Verify critical data resides in named/external volumes or protected host paths.
- [ ] Verify latest backups and restore capability.
- [ ] Distinguish `docker compose down` from `docker compose down -v`.
- [ ] Do not use `-v` unless intentionally deleting project data.
- [ ] Check external volumes and whether other projects share resources.
- [ ] Verify UID/GID, mode, filesystem, and available space.
- [ ] Confirm the application is stopped or consistently backed up before copying data files.
- [ ] Document volume sources and mount targets in operational runbooks.
- [ ] After `up`, verify data integrity and application health.

## Common Misconceptions

### `down` Always Deletes Volumes

`docker compose down` keeps named volumes by default. Only `-v` requests removal of Compose-managed named volumes and container-attached anonymous volumes.

### `down -v` Deletes All Data Associated with a Project

This command does not delete host bind mount data and does not delete external volumes. However, it can delete critical Compose-managed named volumes.

### Named Volumes Are Backups

Named volumes preserve data across container lifecycles. They do not protect against accidental deletion, host failure, ransomware, or storage corruption. Independent backups and restore tests remain necessary.

### Bind Mounts and Named Volumes Are the Same

Bind mounts point to specific host paths; named volumes are managed by Docker by name. Permission handling, portability, and lifecycles differ.

### Data Always Survives When a Container Is Recreated

Data in the writable layer is deleted with the container. Only data stored in mounts or external storage systems exists independently.

### Anonymous Volumes Are a Good Choice for Important Data

Anonymous volumes are difficult to identify and intentionally reuse. Use named volumes for stable naming and clear management.

### External Volumes Are Deleted by Compose on `down -v`

External volumes are managed externally and Compose does not delete them. Operators retain responsibility for their lifecycle and backups.

### Having a Volume Means Database Files Can Be Copied Anytime

Copying files of a running database can yield inconsistent copies. Use database backup tools or consistent snapshots.

## Self-Check

1. How does a writable layer differ from a named volume when a container is removed?
2. When should you use a named volume versus a bind mount?
3. Why does Compose typically add a project prefix to volume names?
4. How does `external: true` change volume management responsibility?
5. How do `docker compose down` and `docker compose down -v` differ?
6. Is bind mount data deleted by `down -v`? Explain.
7. Why are anonymous volumes harder to manage than named volumes?
8. What happens when you mount a host directory over a path that already has files in the image?
9. How can you prove that data in a named volume survives `down` and `up`?
10. Why can backing up data files of a running database be inconsistent?
11. How do you restore a volume into a new volume while keeping the old one for comparison?
12. Design a Compose project with a database volume, an uploads directory, and a read-only config directory; describe which data survives `down` and which can be deleted by `down -v`.

By explicitly declaring named volumes, bind mounts, and external volumes—and accurately understanding how `down` and `down -v` behave—learners can replace containers and redeploy Compose projects while maintaining full control over data that must be preserved.
